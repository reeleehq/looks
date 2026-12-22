> built 2026-12-22 03:38 UTC from 6911e8b (main) · looks 0.0.50. Details: build_info.json

# index.html.md

# looks

Named video effects that compile to a backend command, each carrying a **licence tier** — so you can demand commercial-safe-only and get a **refusal** rather than a surprise.

```bash
pip install looks
```

Zero dependencies: ffmpeg is shelled out to, never linked.

```python
from looks.environment import needs_gpl

needs_gpl(["scale", "eq", "lut3d"])  # -> ('eq',)
```

`eq` is the obvious brightness/contrast/gamma filter. It exists **only in a GPL build of ffmpeg**. Nothing in the ffmpeg CLI will tell you, because the binary on your machine runs it fine — and the LGPL-clean way to do the same thing (`curves`, `colorlevels`, `exposure`) is one substitution away. That gap is what this package is for.

## What it does today

```python
from looks.geometry import Size, placement, ffmpeg_chain, social_size

# a vertical phone clip, filled into a 16:9 frame
p = placement(Size(480, 850), social_size("youtube"), mode="fill")
ffmpeg_chain(p)
# 'scale=1920:3400,crop=1920:1080:0:1160'
```

```python
from looks.lut import Ramp, gradient_map, write_cube

# a look, as a colour ramp indexed by lightness
look = gradient_map(
    Ramp.from_hex(
        [
            (8.2, "#2E0C18"),  # the shadow floor — NOT black
            (46.8, "#D5254A"),
            (100.0, "#FEF0DC"),  # the highlight — NOT white
        ]
    )
)
write_cube(look, "look.cube")  # ffmpeg: -vf lut3d=look.cube
```

```python
from looks.measure import measure, dispersion

# how far apart do three sources look, after the effect?
stats = [measure(clip, source_id=name, vf="lut3d=look.cube") for name, clip in sources]
dispersion(stats)  # 2.98 -> the spread you are trying to close
```

```python
# a Look whose flattening scale must be MEASURED per clip, not guessed
look = looks.Look(
    name="que_calor",
    target=looks.Target.SET_RELATIVE,  # the target is the set's own spread
    steps=(looks.Effect(name="flatten", params={"scale": looks.Ref("flatten_scale")}),),
)
looks.resolve(look, {"flatten_scale": 0.5})  # -> refused: one clip cannot answer it
looks.resolve_across(look, probes)  # -> one resolved Look per clip
```

## Why it exists

PyPI has a dozen ffmpeg wrappers. Surveyed, **none of them carries a named-effect registry, and none carries any licence awareness at all** — not a field, not a check, not a warning. Meanwhile the licence facts are genuinely surprising:

- **`eq`, `boxblur`, `cropdetect`, `hqdn3d` and 34 others exist only in a GPL ffmpeg.** Only three of the 38 are colour operations, and each has an LGPL substitute in the same binary — so nothing you want is *unreachable*. But the gated ones are exactly the obvious first reach, and `eq` is the first thing anyone types.
- **`libx264` and `libx265` are FFmpeg’s only software H.264/HEVC encoders**, both GPL. So an LGPL-tier *deliverable* is AV1, VP9, ProRes/FFV1 or hardware. Never x264. The wall is in the encoders, not the filters.
- **`geq` is not GPL** and has not been since FFmpeg 4.3, contrary to widespread belief.
- **`av`, `imageio-ffmpeg` and `opencv-python`’s macOS wheels all declare permissive licences while shipping GPL binaries.** For `av`, three layers disagree: the metadata says BSD-3, FFmpeg’s own `avutil_license()` says LGPLv3, and `otool -L` shows GPL `libx264` and `libx265` actually linked. A licence check that trusts a declared field is not a check.

## Design

**Pure-data specs, separable from execution.** A `Look` is inspectable, persistable, diffable and *costable* before anything runs — the shape `falaw.Plan` has, except the cost unit is **CPU-seconds, not dollars**.

**Unknown is a refusal, never a warning.** That applies to a licence tier, to an ffmpeg build whose `-L` output matches nothing known, and to a clip whose colour range is untagged.

**Two things are deliberately out of scope**, and one of them is enforced rather than documented:

> **Every ffmpeg process `looks` starts ends in `-f null -`.**

That admits every measurement, probe and diagnostic; it excludes every render, encode, mux and concat, and therefore `looks.render()` — which cannot be written without violating it. A convenience render function *will* get used and *will* rebuild one whole-timeline `-filter_complex`, which is a measured 2.3 GB regression on the box this ecosystem deploys to. `looks` emits the chain; you run it. The other exclusion is cut/EDL decisions: an effect says *where a look applies*, never where a cut is.

**Parameters resolve against the clip they apply to.** This is the package’s most expensive lesson, and it is not a nicety. Building the first real look, one global flattening scale made the *softest* of three sources softer still — 46 → 38, where the other two went 35 → 72 and 117 → 114 — so it became the softest thing on screen, and it was the one the viewer complained about. The rule that follows is counter-intuitive: **normalise the OUTPUT across sources, not the input.** Don’t sharpen the soft one; measure post-effect and pick parameters that land the clips in family. Full resolution was available and sharper, and was deliberately *not* used, because it would have made the softest source the sharpest thing in the edit — a new mismatch rather than a fix.

## Status

Building. Shipped so far:

| module                   | what it does                                                                                                                   |
|--------------------------|--------------------------------------------------------------------------------------------------------------------------------|
| `looks.spec`             | `Effect` / `Look` / `Ref` / `Step` / `LookPlan` — what a stylization *is*, before anything runs                                |
| `looks.environment`      | probe an ffmpeg build’s licence and capabilities; FFmpeg’s own gate table                                                      |
| `looks.licence`          | four axes, a ladder that is an explicitly replaceable policy, a 33-row evidence ledger, and refusals that name the alternative |
| `looks.geometry`         | fit / fill / stretch, crop, pad, social presets — pure arithmetic, compiles to any backend                                     |
| `looks.lut`              | gradient-map `.cube` generation, at zero dependencies                                                                          |
| `looks.measure`          | clip statistics via `ffprobe`, with identity fields that refuse a wrong comparison                                             |
| `looks.frame_dependency` | “can this effect flicker?”, decided by four ffmpeg probes                                                                      |
| `looks._run`             | the single process chokepoint, and the invariant guard                                                                         |

**548 tests.** They compose — `looks/tests/test_integration.py` walks the whole stack through the public surface: probe the environment, check the chain against the default ceiling, place a vertical clip into 16:9, verify the look cannot flicker, measure at source and post-effect, and confirm the two are correctly *incomparable*.

Next: the registry, the compiler, and the effect catalogue — see [looks#2](https://github.com/reeleehq/looks/issues/2).

The design of record is [`docs/decisions_and_rationale.md`](docs/decisions_and_rationale.md), backed by the research notes in [`docs/research/`](docs/research/) — thirteen investigations, each adversarially reviewed by a second reader who re-ran every command rather than taking it on trust. That review found a **false permission** in the first version of the gate table (five filters are GPL-gated *indirectly*, through `EXTERNAL_LIBRARY_GPL_LIST`, with no `gpl` token on their own line), which is the kind of error this package exists to prevent and is therefore worth reading about.

## A note on what this is not

`looks` is not legal advice, and a licence tier is a **mechanical reading of published metadata and source**, not an opinion about your situation. What it can do is refuse to let a chain reach a filter your declared ceiling forbids, and tell you which substitution gets you the same result. What it cannot do is know what you are shipping, to whom, under what agreement.

## License

MIT


# api.html.md

# API reference

| [`looks`](_autosummary/looks.html.md#module-looks)   | A facade over video stylization: named effects carrying a licence tier.   |
|-----------------------------------------------------------------------|---------------------------------------------------------------------------|


# _autosummary/looks.html.md

# looks

A facade over video stylization: named effects carrying a licence tier.

Named effects that compile to a backend command, each carrying a licence tier,
so a caller can demand commercial-safe-only and get a **refusal** rather than a
surprise. Pure-data specs, separable from execution — the `falaw.Plan` shape,
except the cost unit is CPU-seconds rather than dollars.

The one call that shows what this is for:

```default
>>> from looks import needs_gpl
>>> needs_gpl(['scale', 'eq', 'lut3d'])
('eq',)
```

`eq` is the obvious brightness/contrast/gamma filter, and it exists \*\*only in
a GPL build of ffmpeg\*\*. Nothing in the ffmpeg CLI will tell you, because the
binary on your machine runs it fine — and `curves` / `colorlevels` /
`exposure` do the same job in an LGPL one.

**Zero dependencies.** ffmpeg is shelled out to, never linked.

This namespace is **curated**: it carries the surface a caller uses, not
everything the package defines. Reach into a submodule for the rest —
[`looks.spec`](_autosummary/looks.spec.html.md#module-looks.spec), [`looks.environment`](_autosummary/looks.environment.html.md#module-looks.environment), [`looks.licence`](_autosummary/looks.licence.html.md#module-looks.licence),
[`looks.fflex`](_autosummary/looks.fflex.html.md#module-looks.fflex) (the filtergraph parse, the inverse of the escape),
[`looks.geometry`](_autosummary/looks.geometry.html.md#module-looks.geometry), [`looks.lut`](_autosummary/looks.lut.html.md#module-looks.lut), [`looks.measure`](_autosummary/looks.html.md#looks.measure),
[`looks.frame_dependency`](_autosummary/looks.frame_dependency.html.md#module-looks.frame_dependency).

One rename happens at this boundary and nowhere else: `frame_dependency`’s
`classify` is exported as [`classify_dependency()`](_autosummary/looks.html.md#looks.classify_dependency), because
`licence.classify` has the better claim to the bare name here — a caller
reaching for `looks.classify` wants the licence question. Inside the
submodule it keeps its own short name.

Two names are deliberately absent, and a test asserts it: there is no
`render` and no `apply`. Every ffmpeg process this package starts ends in
`-f null -` — it emits the chain, and the caller runs it. See
`looks._run`.

### Functions

| [`probe`](_autosummary/looks.html.md#looks.probe)([ffmpeg, timeout])                           | Interrogate one ffmpeg binary.                                                                                                                         |
|-----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`needs_gpl`](_autosummary/looks.html.md#looks.needs_gpl)(filters, \*[, known])                    | Which of `filters` exist only in a GPL build, in the order given.                                                                                      |
| [`known_filters`](_autosummary/looks.html.md#looks.known_filters)()                                    | Every filter name FFmpeg n8.1 declares — the universe [`needs_gpl()`](_autosummary/looks.html.md#looks.needs_gpl) checks against.                     |
| [`gpl_only_filters`](_autosummary/looks.html.md#looks.gpl_only_filters)()                                 | Filter names FFmpeg gates behind `--enable-gpl`.                                                                                                       |
| [`terms_for`](_autosummary/looks.html.md#looks.terms_for)(provider[, realisation, component])      | Every ledger row matching a provider, optionally narrowed.                                                                                             |
| [`ffmpeg_terms`](_autosummary/looks.html.md#looks.ffmpeg_terms)(env, \*[, realisation, today])        | One probed ffmpeg binary, as [`Terms`](_autosummary/looks.html.md#looks.Terms).                                                                   |
| [`classify`](_autosummary/looks.html.md#looks.classify)(terms, \*[, today])                       | Locate `terms` in the axis space.                                                                                                                      |
| [`assess`](_autosummary/looks.html.md#looks.assess)(terms, \*[, order, today])                  | Assess a provider made of several components: **the worst one wins.**                                                                                  |
| [`assess_ffmpeg_chain`](_autosummary/looks.html.md#looks.assess_ffmpeg_chain)(filters, \*, env[, ...])       | The licence position of a filter chain on one probed binary.                                                                                           |
| [`check`](_autosummary/looks.html.md#looks.check)(assessment, policy, subject, \*[, ...])      | Raise unless `policy` admits `assessment`.                                                                                                             |
| [`unverified_claims`](_autosummary/looks.html.md#looks.unverified_claims)()                                | What the research explicitly did **not** establish.                                                                                                    |
| [`resolve`](_autosummary/looks.html.md#looks.resolve)(look[, probe])                             | Replace every [`Ref`](_autosummary/looks.html.md#looks.Ref) from one clip's `probe`.                                                            |
| [`resolve_across`](_autosummary/looks.html.md#looks.resolve_across)(look, probes)                       | One resolved Look per probe — N in, N out.                                                                                                             |
| [`select_impl`](_autosummary/looks.html.md#looks.select_impl)(effect, candidates, \*[, policy, ...]) | Choose an implementation for `effect`, or raise saying why not.                                                                                        |
| [`look_to_dict`](_autosummary/looks.html.md#looks.look_to_dict)(look)                                 | A JSON-able form of a Look, carrying its schema tag.                                                                                                   |
| [`look_from_dict`](_autosummary/looks.html.md#looks.look_from_dict)(d)                                  | Rebuild a Look.                                                                                                                                        |
| [`plan_to_dict`](_autosummary/looks.html.md#looks.plan_to_dict)(plan)                                 | A JSON-able form of a plan, carrying its schema tag.                                                                                                   |
| [`plan_from_dict`](_autosummary/looks.html.md#looks.plan_from_dict)(d, \*, impls)                       | Rebuild a plan, given the implementations its steps name.                                                                                              |
| [`look_hash`](_autosummary/looks.html.md#looks.look_hash)(look)                                    | Structural identity of the authored **intent**.                                                                                                        |
| [`plan_hash`](_autosummary/looks.html.md#looks.plan_hash)(plan)                                    | Identity of the compiled pipeline — *will this produce the same pixels?*                                                                               |
| [`output_key`](_autosummary/looks.html.md#looks.output_key)(plan, source_digest)                    | The content-addressed key of what this plan makes from these bytes.                                                                                    |
| [`placement`](_autosummary/looks.html.md#looks.placement)(source, target, \*[, mode, rounding])    | The full geometric answer for one clip.                                                                                                                |
| [`reframe`](_autosummary/looks.html.md#looks.reframe)(source, target, \*[, mode, backdrop, ...]) | [`placement()`](_autosummary/looks.html.md#looks.placement) plus a backdrop.                                                                          |
| [`scaled_size`](_autosummary/looks.html.md#looks.scaled_size)(source, target, \*[, mode, rounding])  | The size the source is scaled to, before any crop or pad.                                                                                              |
| [`ffmpeg_chain`](_autosummary/looks.html.md#looks.ffmpeg_chain)(placement, \*[, backdrop])            | The resolved `scale,crop,pad` chain for one placement.                                                                                                 |
| [`snap_even`](_autosummary/looks.html.md#looks.snap_even)(size)                                    | Both axes rounded **down** to even — the yuv420p requirement.                                                                                          |
| [`social_size`](_autosummary/looks.html.md#looks.social_size)(name)                                  | Resolve a `SOCIAL_SIZES` preset name.                                                                                                                  |
| [`register_effect`](_autosummary/looks.html.md#looks.register_effect)(impl, compiler, \*\*kwargs)        | Register into `REGISTRY`.                                                                                                                              |
| [`effects`](_autosummary/looks.html.md#looks.effects)()                                          | Every effect `REGISTRY` can serve.                                                                                                                     |
| [`compile_look`](_autosummary/looks.html.md#looks.compile_look)(look, \*[, clip, env, policy, ...])   | Compile a Look into a plan.                                                                                                                            |
| [`audit`](_autosummary/looks.html.md#looks.audit)(plan, \*[, policy, registry])                | Re-check a plan against its own declared ceiling.                                                                                                      |
| [`describe`](_autosummary/looks.html.md#looks.describe)(plan)                                     | A plan as a few lines of text — for a CLI, a log, or a review.                                                                                         |
| [`payloads`](_autosummary/looks.html.md#looks.payloads)(plan[, backend])                          | Every step's payload, optionally for one backend.                                                                                                      |
| [`unmet_filters`](_autosummary/looks.html.md#looks.unmet_filters)(plan, env)                           | Filters this plan needs that this binary does not have.                                                                                                |
| [`blended_frames`](_autosummary/looks.html.md#looks.blended_frames)(transition, fps, \*[, offset])      | How many frames will be a mixture of the two shots.                                                                                                    |
| [`is_hard_cut`](_autosummary/looks.html.md#looks.is_hard_cut)(transition, fps, \*[, offset])         | Will this transition produce no blended frame at all?                                                                                                  |
| [`check_visible`](_autosummary/looks.html.md#looks.check_visible)(transition, fps, \*[, offset])       | Raise unless the transition will actually be seen.                                                                                                     |
| [`xfade_options`](_autosummary/looks.html.md#looks.xfade_options)(transition, \*, offset[, fps, ...])  | The `xfade` options for this transition — options, not a filter.                                                                                       |
| [`solve_across`](_autosummary/looks.html.md#looks.solve_across)(candidates, \*[, statistic, ...])     | One parameter value per clip, so the set's measurements sit close together.                                                                            |
| [`probes_for`](_autosummary/looks.html.md#looks.probes_for)(spread, parameter)                      | A [`Spread`](_autosummary/looks.html.md#looks.Spread) as the probes [`looks.resolve_across()`](_autosummary/looks.html.md#looks.resolve_across) takes. |
| [`pipe_plan`](_autosummary/looks.html.md#looks.pipe_plan)(plan, \*, source[, clip, pix_fmt])       | Arrange a compiled plan as processes — emitted as data, never started.                                                                                 |
| [`runs`](_autosummary/looks.html.md#looks.runs)(plan)                                         | Maximal runs of consecutive steps sharing a backend.                                                                                                   |
| [`materialize`](_autosummary/looks.html.md#looks.materialize)(plan, \*[, into, name_of])             | Build every artifact this plan asks for, and return a plan that has them.                                                                              |
| [`cube_file`](_autosummary/looks.html.md#looks.cube_file)(spec, \*[, size, title, into])           | Ensure the cube for `spec` exists on disk, and say where.                                                                                              |
| [`pending`](_autosummary/looks.html.md#looks.pending)(plan)                                      | The cube addresses this plan needs and has not been given.                                                                                             |
| [`cache_dir`](_autosummary/looks.html.md#looks.cache_dir)([into])                                  | Where cubes are kept, resolved in one place.                                                                                                           |
| [`sweep`](_autosummary/looks.html.md#looks.sweep)([into, keep])                                | Delete cached cubes, optionally keeping a set of keys.                                                                                                 |
| [`vf`](_autosummary/looks.html.md#looks.vf)(plan, \*[, gate])                               | A whole plan as one `-vf` fragment: input-index-free, splice-ready.                                                                                    |
| [`filter_string`](_autosummary/looks.html.md#looks.filter_string)(name[, options])                     | One filter, with its options escaped.                                                                                                                  |
| [`escape_filter_value`](_autosummary/looks.html.md#looks.escape_filter_value)(value)                         | Escape a value for use as a filter option inside a filtergraph.                                                                                        |
| [`register_defaults`](_autosummary/looks.html.md#looks.register_defaults)([registry])                      | Register the built-in ffmpeg effects.                                                                                                                  |
| [`compile_motion`](_autosummary/looks.html.md#looks.compile_motion)(keyframes, \*[, output, fps, ...])  | A camera path to an ffmpeg fragment, filter chosen by what the path does.                                                                              |
| [`crop_fragment`](_autosummary/looks.html.md#looks.crop_fragment)(keyframes)                           | A path of constant window size, compiled to `crop`.                                                                                                    |
| [`zoompan_fragment`](_autosummary/looks.html.md#looks.zoompan_fragment)(keyframes, \*, output, fps)       | A path whose window size varies, compiled to `zoompan`.                                                                                                |
| [`reframe_motion`](_autosummary/looks.html.md#looks.reframe_motion)(keyframes, \*[, aspect_tolerance])  | Split a path into a static reframing crop and a path relative to it.                                                                                   |
| [`is_source_shaped`](_autosummary/looks.html.md#looks.is_source_shaped)(keyframes)                        | Is every window geometrically similar to the whole frame?                                                                                              |
| [`gradient_map`](_autosummary/looks.html.md#looks.gradient_map)(ramp, \*[, accent, contrast, lift])   | Build a [`GradientMap`](_autosummary/looks.html.md#looks.GradientMap), warning about a ramp that reaches black.                                         |
| [`cube_text`](_autosummary/looks.html.md#looks.cube_text)(spec, \*[, size, title])                 | Render an Iridas `.cube` for `spec`, as text.                                                                                                          |
| [`cube_key`](_autosummary/looks.html.md#looks.cube_key)(spec, \*[, size, title])                  | A content hash of everything that determines the file's bytes.                                                                                         |
| [`write_cube`](_autosummary/looks.html.md#looks.write_cube)(spec, path, \*[, size, title])          | Write the `.cube` for `spec` to `path` and return it.                                                                                                  |
| [`measure`](_autosummary/looks.html.md#looks.measure)(source, \*[, source_id, vf, frames, ...])  | Measure one clip, at the source or through a Look's compiled chain.                                                                                    |
| [`compare`](_autosummary/looks.html.md#looks.compare)(a, b)                                      | Raise [`Incomparable`](_autosummary/looks.html.md#looks.Incomparable) unless `a` and `b` can be compared.                                                |
| [`dispersion`](_autosummary/looks.html.md#looks.dispersion)(stats, \*[, key])                       | The max/min ratio of `key` across `stats` — the quantity to minimise.                                                                                  |
| [`color_range`](_autosummary/looks.html.md#looks.color_range)(source, \*[, ffprobe, timeout])        | What range `source` **declares**, with `untagged` as a real answer.                                                                                    |
| [`classify_dependency`](_autosummary/looks.html.md#looks.classify_dependency)(chain, \*[, ffprobe, timeout]) | Measure what `chain` depends on.                                                                                                                       |
| [`assert_flicker_free`](_autosummary/looks.html.md#looks.assert_flicker_free)(chain, \*\*kwargs)             | Raise unless `chain` provably cannot flicker.                                                                                                          |

### Classes

| [`FfmpegEnv`](_autosummary/looks.html.md#looks.FfmpegEnv)([path, version, licence, filters, ...])   | One machine's ffmpeg, as far as it can be determined without running it.                                         |
|------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------|
| [`Licence`](_autosummary/looks.html.md#looks.Licence)(\*values)                                   | What licence an ffmpeg build carries, as `ffmpeg -L` reports it.                                                 |
| [`Terms`](_autosummary/looks.html.md#looks.Terms)(\*, provider, realisation, spdx, coupling)    | What one component declares about itself.                                                                        |
| [`Coupling`](_autosummary/looks.html.md#looks.Coupling)(\*values)                                  | How the implementation is reached — whether copyleft can touch us.                                               |
| [`Reach`](_autosummary/looks.html.md#looks.Reach)(\*values)                                     | How far the implementation's copyleft extends.                                                                   |
| [`Conveyance`](_autosummary/looks.html.md#looks.Conveyance)(\*values)                                | Whether a *declared dependency closure* ships the implementation.                                                |
| [`FieldOfUse`](_autosummary/looks.html.md#looks.FieldOfUse)(\*values)                                | Whether the *purpose* is permitted.                                                                              |
| [`Tier`](_autosummary/looks.html.md#looks.Tier)(\*values)                                      | A rung on a ladder that is **policy, not fact**.                                                                 |
| [`Verdict`](_autosummary/looks.html.md#looks.Verdict)(\*values)                                   | Which region of the axis space the terms landed in.                                                              |
| [`Assessment`](_autosummary/looks.html.md#looks.Assessment)(\*, terms, tier, verdict[, ...])         | Where [`classify()`](_autosummary/looks.html.md#looks.classify) located some terms.                            |
| [`Policy`](_autosummary/looks.html.md#looks.Policy)(\*[, max_tier, ...])                         | A ceiling, plus the thing a ceiling deliberately cannot reach.                                                   |
| [`Effect`](_autosummary/looks.html.md#looks.Effect)(\*, name[, params, at, impl, backend, ...])  | One named operation the caller asks for.                                                                         |
| [`Look`](_autosummary/looks.html.md#looks.Look)(\*[, steps, name, policy, order, ...])         | An ordered stack of Effects plus a policy.                                                                       |
| [`Ref`](_autosummary/looks.html.md#looks.Ref)(key[, default])                                 | A parameter that cannot be known until the clip is measured.                                                     |
| [`Span`](_autosummary/looks.html.md#looks.Span)([start, end])                                  | Seconds, relative to frame 0 **as the host's decoder will see it**.                                              |
| [`ClipSpec`](_autosummary/looks.html.md#looks.ClipSpec)(\*, width, height, fps[, ...])             | The clip a plan is compiled **against**.                                                                         |
| [`Target`](_autosummary/looks.html.md#looks.Target)(\*values)                                    | What a Look's parameters resolve **against** — RULE N.                                                           |
| [`ImplRef`](_autosummary/looks.html.md#looks.ImplRef)(\*, effect, impl, backend, terms[, ...])    | What an implementation declares about itself — **terms, never a tier**.                                          |
| [`Step`](_autosummary/looks.html.md#looks.Step)(\*, effect, impl, tier[, params, at, ...])     | One compiled operation.                                                                                          |
| [`LookPlan`](_autosummary/looks.html.md#looks.LookPlan)(\*[, steps, clip, env, look_name, ...])    | The compiled pipeline: what will run, against which clip and which binary.                                       |
| [`Size`](_autosummary/looks.html.md#looks.Size)(width, height)                                 | A pixel size.                                                                                                    |
| [`Box`](_autosummary/looks.html.md#looks.Box)(x, y, width, height)                            | An axis-aligned pixel box, top-left origin, y downwards.                                                         |
| [`Placement`](_autosummary/looks.html.md#looks.Placement)(source, target, scale[, crop, ...])       | Scale the source to `scale`, take `crop` out, put it at `offset`.                                                |
| [`Reframe`](_autosummary/looks.html.md#looks.Reframe)(placement[, backdrop])                      | A placement plus what fills the part of the target it does not cover.                                            |
| [`Solid`](_autosummary/looks.html.md#looks.Solid)([rgb])                                        | A flat colour behind the placed frame.                                                                           |
| [`Blurred`](_autosummary/looks.html.md#looks.Blurred)([sigma, dim])                               | A blurred, dimmed copy of the source, scaled to cover — the "social" look.                                       |
| [`EffectRegistry`](_autosummary/looks.html.md#looks.EffectRegistry)([name])                              | Effect name to implementations, and implementation key to code.                                                  |
| [`Ripple`](_autosummary/looks.html.md#looks.Ripple)(duration_s[, amplitude, wavelengths, ...])   | A dream transition: the picture ripples, blooms and dissolves into the next.                                     |
| [`Transition`](_autosummary/looks.html.md#looks.Transition)(duration_s[, curve])                     | How a shot blends in from its predecessor.                                                                       |
| [`Candidate`](_autosummary/looks.html.md#looks.Candidate)(value, stats)                             | One candidate parameter value, and what it measured.                                                             |
| [`Choice`](_autosummary/looks.html.md#looks.Choice)(source_id, value, statistic)                 | The value one clip was given, and the measurement that justifies it.                                             |
| [`Spread`](_autosummary/looks.html.md#looks.Spread)(choices, ratio, log_spread, ...[, ...])      | The answer: one choice per clip, and how consistent the set now is.                                              |
| [`PipePlan`](_autosummary/looks.html.md#looks.PipePlan)(segments, boundaries[, source])            | The whole arrangement, as data.                                                                                  |
| [`FrameSegment`](_autosummary/looks.html.md#looks.FrameSegment)(op, decode, encode, pix_fmt, ...)      | One ffmpeg → Python → ffmpeg segment.                                                                            |
| [`FilterSegment`](_autosummary/looks.html.md#looks.FilterSegment)(vf)                                   | A run of ffmpeg steps with no frame operation in it: one `-vf`.                                                  |
| [`Materialised`](_autosummary/looks.html.md#looks.Materialised)(path, key, hit)                        | One cube on disk, and whether this call is what put it there.                                                    |
| [`Window`](_autosummary/looks.html.md#looks.Window)(x, y, w, h)                                  | A concrete [`WindowLike`](_autosummary/looks.html.md#looks.WindowLike), for callers who do not already have one. |
| [`WindowLike`](_autosummary/looks.html.md#looks.WindowLike)(\*args, \*\*kwargs)                      | Burns' convention: normalised, top-left origin, window fractions.                                                |
| [`Keyframe`](_autosummary/looks.html.md#looks.Keyframe)(t, window)                                 | A window, at a time in seconds from the start of the clip.                                                       |
| [`Ramp`](_autosummary/looks.html.md#looks.Ramp)(stops)                                         | Colours ordered by lightness — the whole specification of a gradient map.                                        |
| [`Accent`](_autosummary/looks.html.md#looks.Accent)(ramp[, hue, hue_width, ...])                 | A second ramp for colours the main ramp should not flatten.                                                      |
| [`GradientMap`](_autosummary/looks.html.md#looks.GradientMap)(ramp[, accent, contrast, lift])         | A ramp, an optional accent, and the tone adjustment applied before both.                                         |
| [`ClipStats`](_autosummary/looks.html.md#looks.ClipStats)(source_id, stage, instrument, ...)        | What one source contributes to one stage of one pipeline, as measured.                                           |
| [`Dependency`](_autosummary/looks.html.md#looks.Dependency)(\*values)                                | What an effect's output depends on, worst case.                                                                  |
| [`DependencyReport`](_autosummary/looks.html.md#looks.DependencyReport)(dependency[, time_delta, ...])     | What the two probes measured, and what follows from it.                                                          |

### Exceptions

| [`UnknownFilter`](_autosummary/looks.html.md#looks.UnknownFilter)          | A filter name that is not in any known universe.                                                           |
|-------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------|
| [`LooksLicenceError`](_autosummary/looks.html.md#looks.LooksLicenceError)      | Base for every licence refusal.                                                                            |
| [`LicenceForbidden`](_autosummary/looks.html.md#looks.LicenceForbidden)       | Off the ladder, permanently.                                                                               |
| [`LicenceFieldRestricted`](_autosummary/looks.html.md#looks.LicenceFieldRestricted) | Non-commercial / research-only / no-derivatives.                                                           |
| [`LicenceCeilingExceeded`](_autosummary/looks.html.md#looks.LicenceCeilingExceeded) | On the ladder, above the ceiling.                                                                          |
| [`LicenceUnknown`](_autosummary/looks.html.md#looks.LicenceUnknown)         | Undeterminable, unprobeable, or self-contradictory.                                                        |
| [`SpecError`](_autosummary/looks.html.md#looks.SpecError)              | A Look or a plan that cannot mean what it says.                                                            |
| [`SchemaError`](_autosummary/looks.html.md#looks.SchemaError)            | A serialised document this build cannot read.                                                              |
| [`SpanUnsupported`](_autosummary/looks.html.md#looks.SpanUnsupported)        | An `Effect.at` given to an implementation that cannot be gated.                                            |
| [`UnresolvedParameter`](_autosummary/looks.html.md#looks.UnresolvedParameter)    | A [`Ref`](_autosummary/looks.html.md#looks.Ref) the probe did not answer, and which has no default. |
| [`GeometryError`](_autosummary/looks.html.md#looks.GeometryError)          | A size or mode that cannot produce a placement.                                                            |
| [`RegistryError`](_autosummary/looks.html.md#looks.RegistryError)          | A registration that would make a later refusal point at the wrong thing.                                   |
| [`ImplConflict`](_autosummary/looks.html.md#looks.ImplConflict)           | That key is taken.                                                                                         |
| [`UnknownImpl`](_autosummary/looks.html.md#looks.UnknownImpl)            | A plan names an implementation this process does not have.                                                 |
| [`StageOrderWarning`](_autosummary/looks.html.md#looks.StageOrderWarning)      | A Look puts an effect in a stage the catalogue measured as wrong.                                          |
| [`CompileError`](_autosummary/looks.html.md#looks.CompileError)           | A Look that cannot be compiled against this clip and this binary.                                          |
| [`PlanRefused`](_autosummary/looks.html.md#looks.PlanRefused)            | A stored plan that may not be run as it stands.                                                            |
| [`TransitionError`](_autosummary/looks.html.md#looks.TransitionError)        | A transition that cannot be honoured as asked.                                                             |
| [`AcrossError`](_autosummary/looks.html.md#looks.AcrossError)            | A set-relative question that cannot be answered as asked.                                                  |
| [`PipeError`](_autosummary/looks.html.md#looks.PipeError)              | A plan that cannot be arranged as a pipe, or not safely.                                                   |
| [`CacheError`](_autosummary/looks.html.md#looks.CacheError)             | The cache could not produce a usable file.                                                                 |
| [`FfmpegBackendError`](_autosummary/looks.html.md#looks.FfmpegBackendError)     | A step that cannot be expressed as a filter fragment.                                                      |
| [`MotionError`](_autosummary/looks.html.md#looks.MotionError)            | A path that cannot be compiled, or that would compile to a lie.                                            |
| [`LutError`](_autosummary/looks.html.md#looks.LutError)               | A ramp or lattice that cannot produce a usable LUT.                                                        |
| [`MeasurementError`](_autosummary/looks.html.md#looks.MeasurementError)       | A measurement that could not be taken, or one that must not be compared.                                   |
| [`Incomparable`](_autosummary/looks.html.md#looks.Incomparable)           | Two measurements whose identity fields disagree.                                                           |

### *class* looks.Accent(ramp, hue=52.0, hue_width=14.0, min_saturation=0.42, saturation_soft=0.3, strength=0.7)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A second ramp for colours the main ramp should not flatten.

A pure gradient map erases every hue distinction. When the reference keeps
one — the first real look kept warm accents, 9.35% of pixels and every one
warm — a second ramp is blended in, weighted by how saturated the source
pixel is and how close its hue sits to [`hue`](_autosummary/looks.html.md#looks.Accent.hue).

#### ramp

The colours this accent maps to, indexed by lightness exactly as
the main ramp is.

* **Type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### hue

Centre of the hue band to rescue, in degrees.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### hue_width

Gaussian sigma of the hue window, in degrees.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### min_saturation

Below this saturation, weight is zero — an accent keyed
on hue alone would recolour every near-grey pixel whose hue is
numerically nearby but perceptually meaningless.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### saturation_soft

Saturation range over which weight ramps from 0 to 1.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### strength

Maximum blend weight, in `[0, 1]`.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### weight(rgb)

Blend weight for one source colour, in `[0, strength]`.

### Examples

```pycon
>>> gold = Ramp.from_hex([(0.0, '#2A1206'), (100.0, '#FEF6DF')])
>>> a = Accent(ramp=gold)
>>> round(a.weight((0.95, 0.82, 0.15)), 3)      # a saturated amber
0.695
>>> a.weight((0.5, 0.5, 0.5))                   # grey: no hue to rescue
0.0
>>> a.weight((0.15, 0.30, 0.65))                # blue: outside the band
0.0
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### *exception* looks.AcrossError

Bases: [`MeasurementError`](_autosummary/looks.html.md#looks.MeasurementError)

A set-relative question that cannot be answered as asked.

### *class* looks.Assessment(`*`, terms, tier, verdict, reasons=(), advisories=(), parts=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Where [`classify()`](_autosummary/looks.html.md#looks.classify) located some terms. Not a permission.

`tier is None` means *no rung* — either an axis is unknown or the terms
are in the forbidden region. A `Verdict.FIELD_RESTRICTED` assessment
**still carries its rung**, and that is the fix for a real defect: with the
rung dropped, honouring a field-of-use opt-in left nothing for the ceiling
test to compare, so opting into a research model silently waived the
copyleft ceiling as well.

#### advisories *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

live patents,
recorded conditions, stale evidence, an explicit reach override.

* **Type:**
  Things a caller must be told but which are not refusals

#### parts *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Assessment](_autosummary/looks.licence.html.md#looks.licence.Assessment), ...]*

The per-component assessments when this came from [`assess()`](_autosummary/looks.html.md#looks.assess).
[`check()`](_autosummary/looks.html.md#looks.check) applies the ceiling to **every** part, so a composite
cannot admit something one of its components would not.

#### *property* severity *: [int](https://docs.python.org/3/builtins/functions.html#int)*

Rank in `_VERDICT_SEVERITY`; higher is louder.

### *class* looks.Blurred(sigma=15.0, dim=0.7)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A blurred, dimmed copy of the source, scaled to cover — the “social” look.

This is `mixing`’s `method="social"`, separated from the fit mode so that
the two compose. Its defaults reproduce that branch.

### Examples

```pycon
>>> Blurred().sigma, Blurred().dim
(15.0, 0.7)
```

### *class* looks.Box(x, y, width, height)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

An axis-aligned pixel box, top-left origin, y downwards.

Deliberately **not** `burns.Rect`: that one is normalised to `[0, 1]`
over a source image and interpolates over time. This one is integer pixels
in one frame and does not move. The distinction is the same one that keeps
the two packages apart — `burns` owns *authored* geometry over time,
`looks` owns geometry *derived* from a pair of sizes.

### Examples

```pycon
>>> Box(240, 0, 1439, 1080).size
Size(width=1439, height=1080)
```

#### *property* size *: [Size](_autosummary/looks.geometry.html.md#looks.geometry.Size)*

The dimensions as a [`Size`](_autosummary/looks.html.md#looks.Size).

### *exception* looks.CacheError

Bases: [`LutError`](_autosummary/looks.lut.html.md#looks.lut.LutError)

The cache could not produce a usable file.

### *class* looks.Candidate(value, stats)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One candidate parameter value, and what it measured.

`value` is whatever the parameter is — a flattening scale, a sigma, a
level count. It is carried opaquely: this module compares *measurements*,
never parameters.

### *class* looks.Choice(source_id, value, statistic)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The value one clip was given, and the measurement that justifies it.

### *class* looks.ClipSpec(`*`, width, height, fps, duration_s=None, pix_fmt=None, color_range=None, color_space=None, sar=None, origin_s=None, color_assumed=False)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The clip a plan is compiled **against**. Not a file, not bytes.

The colour fields are not decoration; without them the plan’s central
promise is false. Measured on an untagged full-range source against a
correctly-tagged reference, the max channel error is 27/255 fixing
**neither** range nor matrix, **19** fixing range only, **20** fixing matrix
only, and **2** fixing both. Two independent unknowns, and half a fix is
barely a fix — so two clips identical in geometry but differing in colour
produce visibly different pixels through the same LUT, and a
[`plan_hash()`](_autosummary/looks.html.md#looks.plan_hash) that omits them is lying.

`sar` is here because `xfade` silently tolerates a sample-aspect
mismatch and stamps its output 1:1 — the false-permission direction, in a
package built on refusal.

`None` means **not declared**, which is a third value and never a synonym
for a default.

### Examples

```pycon
>>> c = ClipSpec(width=1920, height=1080, fps=30.0)
>>> c.color_range is None            # untagged is a THIRD value
True
>>> c.aspect
1.7777777777777777
>>> ClipSpec(width=0, height=1080, fps=30.0)
Traceback (most recent call last):
...
looks.spec.SpecError: a ClipSpec needs positive dimensions, got 0x1080
```

#### *property* aspect *: [float](https://docs.python.org/3/builtins/functions.html#float)*

Display aspect, honouring `sar` when it is declared.

#### color_assumed *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

`color_space` was **assumed** by the caller (rule 22’s escape), not
read from the file. It is part of the plan’s identity: a plan built on a
guess must not hash like one built on a probe.

#### *property* colour_is_declared *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether both colour unknowns are answered.

Read this before trusting a colour operation: half the tags is barely
better than none.

### Examples

```pycon
>>> ClipSpec(width=2, height=2, fps=1.0).colour_is_declared
False
>>> ClipSpec(width=2, height=2, fps=1.0, color_range="limited",
...          color_space="bt709").colour_is_declared
True
```

#### origin_s *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[float](https://docs.python.org/3/builtins/functions.html#float)]*

The filter-timeline time of this part’s frame 0, as the host’s decoder
will see it. **\`None\` means undeclared, and undeclared is not 0.**

Measured (rule 28): an INPUT-side `-ss` rebases the filter timeline to
0, an OUTPUT-side one does not. So what a [`Span`](_autosummary/looks.html.md#looks.Span) of “4 s to 5 s”
selects is a property of *the host’s seek style*, not of the clip — and
assuming 0 for a host that seeks on the output side puts the right look
on the wrong frames, with no error anywhere. `muvid` seeks input-side, so
0 is correct for the first consumer and wrong in general, which is
exactly why it must be said rather than defaulted.

### *class* looks.ClipStats(source_id, stage, instrument, luma_space, sample_spec, n_frames, sharpness=None, sharpness_unit='', sharpness_space='full_y', luma=None, saturation_mean=None, temporal_delta=None, blur=None, color_range='untagged', extra=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What one source contributes to one stage of one pipeline, as measured.

The first five fields are the value’s **identity**, not decoration. Two
`ClipStats` are comparable only if `stage`, `instrument`,
`luma_space` and `sample_spec` all agree — [`compare()`](_autosummary/looks.html.md#looks.compare) raises
otherwise.

#### source_id

Whatever the caller calls this clip. Never a path, so a
measurement survives the file moving.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### stage

`source` or `post_effect`. See `Stage`.

* **Type:**
  [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'source'`, `'post_effect'`]

#### instrument

What took the measurement, including its version.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### luma_space

See `LumaSpace`.

* **Type:**
  [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'coded_y'`, `'full_y'`, `'bgr2gray'`, `'linear_y'`, `'lstar'`]

#### sample_spec

How the frames were chosen. Part of identity because the
sampler moves the answer: taking the median over the 3 widest spans
gave one clip a spatial-information figure of 30.7 where all 17
spans gave 41.9 — a 27% move from the sampler alone.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### n_frames

How many frames were actually measured.

* **Type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

#### sharpness

Higher is sharper, in the instrument’s own units.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### sharpness_unit

What those units are.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### sharpness_space

Which luma the sharpness was computed in — \*\*not
necessarily\*\* [`luma_space`](_autosummary/looks.html.md#looks.ClipStats.luma_space). `siti` works in full range,
`signalstats` in coded, and conflating them makes a 16% metadata
artefact look like a picture difference.

* **Type:**
  [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'coded_y'`, `'full_y'`, `'bgr2gray'`, `'linear_y'`, `'lstar'`]

#### luma

The luma distribution.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[`LumaSummary`]

#### saturation_mean

Mean chroma magnitude.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### temporal_delta

Mean frame-to-frame change. The flicker check as one
number — the shipped look sits at 0.89-1.12x its own source’s.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### blur

`blurdetect`’s estimate. Higher is blurrier, the opposite
direction from [`sharpness`](_autosummary/looks.html.md#looks.ClipStats.sharpness), which is why they are separate
fields rather than one “quality” number.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### color_range

See `ColorRange`.

* **Type:**
  [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'limited'`, `'full'`, `'untagged'`]

#### extra

Instrument-specific values nothing above has a home for.

* **Type:**
  [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### Examples

```pycon
>>> s = ClipStats(source_id='c03', stage='post_effect',
...               instrument='ffmpeg-8.1/siti', luma_space='coded_y',
...               sample_spec='uniform:5', n_frames=5, sharpness=38.4)
>>> s.sharpness
38.4
>>> s.identity
('post_effect', 'ffmpeg-8.1/siti', 'coded_y', 'full_y', 'uniform:5')
```

#### *property* identity *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

The five fields two measurements must share to be comparable.

### *exception* looks.CompileError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A Look that cannot be compiled against this clip and this binary.

### *class* looks.Conveyance(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Whether a *declared dependency closure* ships the implementation.

Whose closure is the load-bearing word. A caller’s pre-existing
`imageio-ffmpeg` is `FINDS` — `looks` does not declare it and
does not convey it. It becomes `CONVEYS` for whoever *does* declare
it, which is why a ledger row is keyed on how you obtain the thing rather
than on the thing: `realisation="system"` finds, `realisation="pypi:x"`
describes the position of a package that declares `x`.

### *class* looks.Coupling(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

How the implementation is reached — whether copyleft can touch us.

This axis and [`Conveyance`](_autosummary/looks.html.md#looks.Conveyance) are the two that separate the four cases
people habitually conflate: executing a copyleft program you found
(`SUBPROCESS` + `FINDS`), executing one you shipped (`+ CONVEYS`),
linking one (`IN_PROCESS`), and calling a hosted one (`SERVICE`).

### *class* looks.Dependency(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What an effect’s output depends on, worst case.

Ordered by how badly each behaves across a cut:

- `INDEPENDENT` — the same input pixel gives the same output pixel,
  always. Cannot flicker. This is what the flagship look is.
- `INDEPENDENT` — no probe could make the effect touch a pixel it
  should not have. **Evidence, not proof** — see the module docstring.
  A pixel-local map and a small spatial filter both land here, and for the
  flicker question that is the right grouping: neither can flicker.
- `TIME_VARYING` — output depends on the frame index or clock.
  Deterministic and reproducible, but it changes: film grain is the wanted
  case.
- `CONTENT_ADAPTIVE` — output depends on the frame’s global
  statistics. **This flickers**, and it is the class the whole
  frame-independence argument is about.
- `TEMPORAL` — output at frame *n* depends on frames before it.
  Structurally incompatible with the execution model this package serves:
  the consumer renders one bounded ffmpeg **per cut**, so a temporal filter
  meets a hard discontinuity at every cut and produces an artefact at every
  one of them.
- `NONDETERMINISTIC` — two applications of the effect to the SAME
  input disagree. A reproducibility hazard rather than a flicker one: a
  re-render produces a different picture. Detected first, because it
  invalidates every other probe here.
- `UNDETERMINED` — a probe could not run. Never a synonym for
  independent.

### *class* looks.DependencyReport(dependency, time_delta=None, content_delta=None, temporal_delta=None, determinism_delta=None, note='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What the two probes measured, and what follows from it.

#### dependency

The verdict.

* **Type:**
  [`Dependency`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.Dependency)

#### time_delta

Largest change between consecutive output frames on a
constant input, out of 255.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### content_delta

Largest change in the constant half when the rest of the
frame changed, out of 255.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### temporal_delta

Largest change in a shared tail when the frames BEFORE
it differed, out of 255.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### determinism_delta

Largest disagreement between two applications of the
effect to the SAME input, out of 255. Nonzero means the effect is
random, and every other number in this report is then meaningless.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### can_flicker

Whether the verdict admits flicker. `None` when
undetermined — **not** `False`, because “we could not tell” and
“it cannot” are different answers and only one of them is a
guarantee.

#### note

Why, when something could not be measured.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### *property* can_flicker *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[bool](https://docs.python.org/3/builtins/functions.html#bool)]*

Whether the chain can flicker; `None` while the dependency is undetermined.

### *class* looks.Effect(`*`, name, params=FrozenMap(), at=None, impl=None, backend=None, metadata=FrozenMap())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One named operation the caller asks for. Pure data; no tier, no impl.

`name` is the **capability** (`"flatten"`, `"posterize"`), never an
implementation. `impl` and `backend` pin *which* answer serves
it — and neither bypasses the ceiling: a pinned implementation above the
policy is still refused, because a pin says which one you want, not that you
may have it.

`metadata` is identity-free labelling and never enters
[`look_hash()`](_autosummary/looks.html.md#looks.look_hash).

### Examples

```pycon
>>> e = Effect(name="posterize", params={"levels": 18})
>>> e.name, e.params["levels"]
('posterize', 18)
>>> e.is_resolved
True
>>> Effect(name="flatten", params={"scale": Ref("s")}).is_resolved
False
>>> Effect(name="")
Traceback (most recent call last):
...
looks.spec.SpecError: an Effect needs a capability name
```

#### *property* is_resolved *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether every parameter is concrete.

#### *property* refs *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Ref](_autosummary/looks.spec.html.md#looks.spec.Ref), ...]*

Every deferred parameter, in no particular order.

#### resolved(probe)

A copy with every [`Ref`](_autosummary/looks.html.md#looks.Ref) replaced, or raise.

* **Return type:**
  [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)

### *class* looks.EffectRegistry(name='looks')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Effect name to implementations, and implementation key to code.

An instance rather than a module global, so a test can build its own and a
consumer can compose several. The module-level functions below delegate to
`REGISTRY`, which is the one the compiler uses by default.

### Examples

```pycon
>>> from looks.licence import terms_for
>>> reg = EffectRegistry()
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0],
...                requires_filters=("lut3d",), rgb_only=True)
>>> _ = reg.register(impl, lambda params, **kw: {"filter": "lut3d"})
>>> reg.effects()
('lut3d',)
>>> reg.implementations("lut3d") == (impl,)
True
```

A key is taken once:

```pycon
>>> reg.register(impl, lambda params, **kw: {})
Traceback (most recent call last):
...
looks.registry.ImplConflict: 'lut3d.ffmpeg.default' is already
registered...
```

An unknown effect is an empty tuple, not an error — asking what is
available is not the same as asking for something:

```pycon
>>> reg.implementations("nonesuch")
()
```

#### check_params(effect, params, `*`, pix_fmt=None)

Refuse parameters this registry’s schema for `effect` rejects.

`pix_fmt` is the format the effect receives, when known: see
[`looks.params.check_params()`](_autosummary/looks.params.html.md#looks.params.check_params).

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### compiler(key)

The code behind a key — how a stored plan becomes runnable work.

Defaults are filled in before the code runs, so the params a plan
stores (as asked, defaults absent) are all it needs.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]

#### cost(key)

The cost estimator, or `None` when none was declared.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]]]

#### declare_params(effect, schema)

Declare an effect’s parameters, once: see [`looks.params`](_autosummary/looks.params.html.md#module-looks.params).

The schema belongs to the registry, not to the package, so a registry
with its own implementation of an effect (a different `flatten`, say)
declares that implementation’s keys and is not bound to ours. An effect
with no declaration is not checked.

* **Raises:**
  [**RegistryError**](_autosummary/looks.html.md#looks.RegistryError) – If the effect already has a different schema.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### effects()

Every effect with at least one implementation, sorted.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### has_params(effect)

Has this registry declared a schema for `effect`?

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### impl(key)

The declaration behind a key.

* **Raises:**
  [**UnknownImpl**](_autosummary/looks.html.md#looks.UnknownImpl) – Naming what is available, because the usual cause is a
      plan compiled where a different set was registered.
* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

#### implementations(effect)

Everything registered for an effect, registration order preserved.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### keeps_depth(key)

Was this implementation registered as keeping the arriving bit depth?

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### register(impl, compiler, `*`, cost=None, tags=(), known_filters=None, keeps_depth=False, takes_frame=False)

Record an implementation. Returns it, so this reads well inline.

* **Parameters:**
  * **impl** ([`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)) – What the implementation declares about itself — terms, never
    a tier.
  * **compiler** ([`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]) – `(params, *, clip, env) -> payload`. Must return plain
    data; the payload is hashed.
  * **cost** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]]]) – `(params, *, clip, env) -> float | None` in CPU-seconds.
    Absent means unknown, which is **not** zero.
  * **tags** ([`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Reserved for consumer-side search, as `xdol.Registry` has.
    Never read by selection — a tag that changed a refusal would be
    a tier a caller could assert.
  * **known_filters** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)]) – The filter universe to validate against. Defaults to
    the one compiled into this package. Pass a binary’s own set to
    validate against that instead.
  * **keeps_depth** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Does the step hand the next one the bit depth it was
    given, on every format in
    [`looks.params.DEPTH_CARRIED_FORMATS`](_autosummary/looks.params.html.md#looks.params.DEPTH_CARRIED_FORMATS)? Measured, never
    assumed: ffmpeg negotiates formats across the whole chain, and
    `eq`, `vignette` (to 8 bits), `noise` and `halation`’s
    `format` (to 16) do not. `compile_look` carries the clip’s
    format past a step only when this is true, for the checks that
    depend on it (issue #52). False, the default, means “not known
    to”, and costs only a check skipped. Only an ffmpeg step can
    claim it: a frame step hands on whatever the pipe carries.
  * **takes_frame** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Call the compiler with `frame=(width, height)` too, the
    size of the frame that reaches the step (`None` when no clip
    was given)? It differs from the clip’s once an earlier step
    declared an `out_size`. Asked for, not passed to all, so a
    compiler written to the signature above keeps working.
* **Raises:**
  * [**ImplConflict**](_autosummary/looks.html.md#looks.ImplConflict) – If the key is taken.
  * [**RegistryError**](_autosummary/looks.html.md#looks.RegistryError) – If the key is not `<effect>.<backend>.<variant>`,
        an ffmpeg implementation names a filter that does not exist,
        or it declares `rgb_only=False` while naming an RGB-only
        filter.
* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

An ffmpeg implementation’s undeclared `rgb_only` is settled here
from its `requires_filters`, so rule 22 never reads `None` for
one: leaving it out is not a way past the refusal. (Changing a
declared `rgb_only` changes `vf`’s pixels; bump `impl_version`.)

#### tags(key)

The tags of the entry registered under `key`.

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)

#### takes_frame(key)

Was this implementation registered as wanting the arriving frame’s size?

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### with_defaults(effect, params)

`params` with this registry’s declared defaults filled in.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.FfmpegBackendError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A step that cannot be expressed as a filter fragment.

### *class* looks.FfmpegEnv(path=None, version=None, licence=Licence.UNKNOWN, filters=frozenset({}), configuration=None, notes=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One machine’s ffmpeg, as far as it can be determined without running it.

#### path

Resolved path to the binary, or `None` if none was found.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### version

The version string from `ffmpeg -version`’s first line, or
`None`.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### licence

What `ffmpeg -L` says. `Licence.UNKNOWN` whenever the
output matched nothing known, the binary was absent, or the probe
failed — three different reasons, one honest answer.

* **Type:**
  [`Licence`](_autosummary/looks.environment.html.md#looks.environment.Licence)

#### filters

Every filter name `ffmpeg -filters` listed. Empty when the
probe failed, which is why [`available`](_autosummary/looks.html.md#looks.FfmpegEnv.available) exists to tell “no
filters” apart from “did not look”.

* **Type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### configuration

The raw `configuration:` line, kept for diagnostics
only. **Never** read it to decide a licence — it is editable by the
builder, which is the whole reason [`licence`](_autosummary/looks.licence.html.md#module-looks.licence) comes from
`-L`.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### notes

Human-readable reasons anything above is missing.

* **Type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### *property* available *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether an ffmpeg binary was found and answered at all.

Distinct from “has no filters”: a probe that could not run leaves
[`filters`](_autosummary/looks.html.md#looks.FfmpegEnv.filters) empty too, and a caller must be able to tell those
apart before concluding anything.

#### fingerprint()

The comparable summary a compiled plan records.

* **Raises:**
  [**RuntimeError**](https://docs.python.org/3/builtins/exceptions.html#RuntimeError) – The probe did not run. A fingerprint of an
      environment nobody looked at would make two plans compiled
      against unknown binaries compare equal, which is the false
      direction.
* **Return type:**
  [`EnvFingerprint`](_autosummary/looks.environment.html.md#looks.environment.EnvFingerprint)

### Examples

```pycon
>>> FfmpegEnv().fingerprint()
Traceback (most recent call last):
...
RuntimeError: cannot fingerprint an ffmpeg that did not answer...
```

#### has_filter(name)

Whether `name` is in this build’s filter table.

Always `False` when the probe did not run — check [`available`](_autosummary/looks.html.md#looks.FfmpegEnv.available)
first if the difference matters to you.

### Examples

```pycon
>>> FfmpegEnv(filters=frozenset({'lut3d'})).has_filter('lut3d')
True
>>> FfmpegEnv(filters=frozenset({'lut3d'})).has_filter('eq')
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### missing(names)

Which of `names` this build does not have, in the order given.

### Examples

```pycon
>>> env = FfmpegEnv(filters=frozenset({'lut3d', 'curves'}))
>>> env.missing(['lut3d', 'eq', 'boxblur'])
('eq', 'boxblur')
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### *class* looks.FieldOfUse(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Whether the *purpose* is permitted. Orthogonal to every axis above.

No SPDX identifier carries this, so it is always a declared column and is
never parsed out of a licence id: `CC-BY-NC-SA-4.0` is a listed
identifier whose non-commercial character is not derivable from the string,
and AnimeGANv2’s terms have no identifier at all.

### *class* looks.FilterSegment(vf)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A run of ffmpeg steps with no frame operation in it: one `-vf`.

#### to_dict()

The stage as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* looks.FrameSegment(op, decode, encode, pix_fmt, width, height, rate, params=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One ffmpeg → Python → ffmpeg segment.

Both argv are input-and-filter only. The caller appends its own encode
settings and destination to `encode`.

#### *property* frame_bytes *: [int](https://docs.python.org/3/builtins/functions.html#int)*

How many bytes one frame occupies on the pipe.

rawvideo has no header, so a consumer that guesses this reads a sheared
picture rather than an error.

#### to_dict()

The stage as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.GeometryError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A size or mode that cannot produce a placement.

### *class* looks.GradientMap(ramp, accent=None, contrast=1.0, lift=0.0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A ramp, an optional accent, and the tone adjustment applied before both.

#### ramp

The main lightness-indexed ramp.

* **Type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### accent

An optional second ramp for a hue band the main ramp would
flatten.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Accent`](_autosummary/looks.lut.html.md#looks.lut.Accent)]

#### contrast

Multiplier applied to `L*` around mid-grey before lookup.
`>1` deepens; the first real look used 1.15.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### lift

`L*` offset applied after `contrast`. Negative darkens.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### Examples

```pycon
>>> gm = GradientMap(ramp=Ramp.from_hex([(0.0, '#1B0610'), (100.0, '#FEF0DC')]))
>>> rgb_to_hex(gm(( 0.0, 0.0, 0.0)))
'#1B0610'
>>> rgb_to_hex(gm(( 1.0, 1.0, 1.0)))
'#FEF0DC'
```

#### to_dict()

A JSON-able form — the thing that is hashed for the cache key.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.ImplConflict

Bases: [`RegistryError`](_autosummary/looks.registry.html.md#looks.registry.RegistryError)

That key is taken. Last-write-wins would change what a stored plan runs.

### *class* looks.ImplRef(`*`, effect, impl, backend, terms, requires_filters=(), impl_version='1', timeline=True, time_varying=None, rgb_only=None, preference=0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What an implementation declares about itself — **terms, never a tier**.

A tier is a position on a policy ladder; terms are what was observed. An
implementation that could declare its own tier could declare itself
acceptable, which is the same failure as an `Effect` carrying one.

#### effect

The capability served.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### impl

`"<effect>.<backend>.<variant>"`, globally unique.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### backend

`"ffmpeg"` | `"frame"` | `"external"`.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### terms

What it is. See [`looks.licence.Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms).

* **Type:**
  [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms)

#### requires_filters

ffmpeg filters this implementation emits.

* **Type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### impl_version

A behaviour lock, not a receipt — “same interface,
changed behaviour” bumps it, and it enters [`plan_hash()`](_autosummary/looks.html.md#looks.plan_hash)
**unconditionally**.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### timeline

Whether it can be gated to an `Effect.at`. Answers a
different question from [`time_varying`](_autosummary/looks.html.md#looks.ImplRef.time_varying) and the two are close
to inverses in practice: `motion.ffmpeg.crop` compiles to
`zoompan`/`crop` expressions that read `in_time` and has
**no** timeline support (`timeline=False`), while every static
grade has timeline support (`timeline=True`) and never reads the
clock. See issue #17.

* **Type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### time_varying

Whether this implementation’s own fragment reads the
clock **regardless of any span** — true only for a camera move
whose expressions reference `in_time`. Distinct from
[`Step.time_varying`](_autosummary/looks.html.md#looks.Step.time_varying), which also accounts for an
`Effect.at` Span gating an otherwise-static filter with
`enable='between(t,...)'`.

\*\*Tri-state, and `None` is not `False`.\*\* The same rule as
`Step.cpu_seconds` and
[`can_flicker`](_autosummary/looks.frame_dependency.html.md#id0):
“we were not told” and “it does not” are different claims, and only
one of them is a guarantee a caller may act on. An implementation
registered without declaring this reads as **unknown**, never as
“does not read the clock” — a silent `False` here is exactly the
false permission that would let muvid#73’s ramp restart ship
unwarned. [`looks.ffmpeg.register_defaults()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.register_defaults) requires every
built-in implementation to declare it explicitly for this reason.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

#### rgb_only

Whether the implementation has a step that only takes RGB,
so the backend converts the picture to RGB and back around it
(rule 22: on such a step the clip’s colour space must be declared
or assumed, because the converter’s own guess shifts luma on
ffmpeg 6.1). Declared on the implementation so the backend-agnostic
compiler asks one flag instead of knowing any backend’s filter
list. **Tri-state:** `None` is undeclared. For an
`ffmpeg` implementation [`EffectRegistry.register()`](_autosummary/looks.html.md#looks.EffectRegistry.register) settles
it from `requires_filters` (and refuses `False` on an RGB-only
filter), so rule 22 never sees `None` there; a `frame`
implementation is always `True` (the pipe hands it RGB frames; it
may not declare `False`); for another backend `None` is not
asserted, and only `True` triggers rule 22.
Changing it changes the backend’s pixels: bump `impl_version`.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

#### preference

Explicit tiebreak within one tier; lower wins.

* **Type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### Examples

```pycon
>>> from looks.licence import terms_for
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0],
...                requires_filters=("lut3d",))
>>> impl.impl_version
'1'
>>> impl.timeline
True
>>> impl.time_varying is None      # undeclared is unknown, not False
True
>>> impl.rgb_only is None
True
```

#### *property* tier *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[Tier](_autosummary/looks.licence.html.md#looks.licence.Tier)]*

The rung its terms project onto, or `None` when off the ladder.

Derived on read, never stored — so it cannot drift from the terms.

### *exception* looks.Incomparable

Bases: [`MeasurementError`](_autosummary/looks.html.md#looks.MeasurementError)

Two measurements whose identity fields disagree.

Deliberately loud. The alternative — comparing them anyway — returns a
confident number produced by two different instruments, which is worse than
a refusal because nothing about it looks wrong.

### *class* looks.Keyframe(t, window)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A window, at a time in seconds from the start of the clip.

```pycon
>>> Keyframe(0.0, Window.full())
Keyframe(t=0.0, window=Window(x=0.0, y=0.0, w=1.0, h=1.0))
```

### *class* looks.Licence(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What licence an ffmpeg build carries, as `ffmpeg -L` reports it.

Ordered from most to least permissive by `LICENCE_ORDER`. `UNKNOWN`
is deliberately *not* on that ladder: it is not a position between two
others, it is the absence of a position, and it must refuse rather than
compare.

### *exception* looks.LicenceCeilingExceeded

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

On the ladder, above the ceiling. Raise it, or pick a lower provider.

### *exception* looks.LicenceFieldRestricted

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

Non-commercial / research-only / no-derivatives. Its OWN opt-in.

### *exception* looks.LicenceForbidden

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

Off the ladder, permanently. There is no opt-in and no ceiling.

### *exception* looks.LicenceUnknown

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

Undeterminable, unprobeable, or self-contradictory. Unknown refuses.

### *class* looks.Look(\*, steps=(), name='', policy=Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)), target=Target.EXTERNAL, metadata=FrozenMap(), version=1)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

An ordered stack of Effects plus a policy. The artifact you ship.

`a + b` concatenates the steps and takes the **stricter** of the two
policies, never the looser — a guarantee composition can silently relax is
not a guarantee. Widening is always a separate deliberate act
([`with_policy()`](_autosummary/looks.html.md#looks.Look.with_policy)).

`policy` is **not** part of [`look_hash()`](_autosummary/looks.html.md#looks.look_hash): a ceiling changes what
a Look is *allowed* to compile to, never what it asks for.

### Examples

```pycon
>>> from looks.licence import Policy, Tier
>>> safe = Look(name="grade", steps=(Effect(name="gamma"),),
...             policy=Policy(max_tier=Tier.PERMISSIVE))
>>> lab = Look(steps=(Effect(name="flatten"),))
>>> (safe + lab).policy.max_tier          # the STRICTER survives
<Tier.PERMISSIVE: 'permissive'>
>>> len((safe + lab).steps)
2
>>> (safe + lab).with_policy(lab.policy).policy.max_tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

#### *property* is_resolved *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether the whole Look is concrete.

#### *property* refs *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Ref](_autosummary/looks.spec.html.md#looks.spec.Ref), ...]*

Every deferred parameter across every step.

#### with_policy(policy)

A copy under a different ceiling — the deliberate widening act.

* **Return type:**
  [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)

### *class* looks.LookPlan(\*, steps=(), clip=None, env=None, look_name='', policy=Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)), probe=FrozenMap(), metadata=FrozenMap(), version=1)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The compiled pipeline: what will run, against which clip and which binary.

The **env fingerprint belongs here and not on the Look**. A `Look` is
portable data; a `LookPlan` is compiled against one binary whose filter
set and licence are part of what determines the pixels — so it says which
one, and that enters [`plan_hash()`](_autosummary/looks.html.md#looks.plan_hash). Folding the environment in does not
break portability, because the portable artifact is the Look.

**The plan holds no live callables.** A plan with a closure in it cannot be
serialised, diffed or hashed, which is the entire reason this shape was
adopted. The callable is resolved from the registry at execution time, by
the runner.

Deliberately not modelled: peak memory and streaming shape. Those are the
executor’s invariant, and a plan claiming to predict them is an invitation
to write the `looks.render()` this package is chartered to stay out of.

### Examples

```pycon
>>> plan = LookPlan()
>>> plan.total_cpu_seconds
0.0
>>> plan.has_unknown_costs
False
>>> plan.realtime_factor is None     # no clip to divide by
True
```

#### *property* has_unknown_costs *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether anything is unpriced. A gate reads this, not the sum.

#### *property* known_cpu_seconds *: [float](https://docs.python.org/3/builtins/functions.html#float)*

The priced part only — the honest half of the pair.

#### *property* realtime_factor *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[float](https://docs.python.org/3/builtins/functions.html#float)]*

CPU-seconds per second of output, or `None` when anything is unknown.

The asymmetry against [`total_cpu_seconds`](_autosummary/looks.html.md#looks.LookPlan.total_cpu_seconds) is deliberate: a sum
must be total to compose, but a headline ratio a human acts on must not
fabricate. Returning `0.0` for “we did not know” is reelee#208’s
failure mode, where a `$0.00`-because-unknown read as “under the
threshold, spend freely”.

#### *property* time_varying *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[bool](https://docs.python.org/3/builtins/functions.html#bool)]*

Whether any compiled step reads the clock — see [`Step.time_varying`](_autosummary/looks.html.md#looks.Step.time_varying).

The question issue #17 was filed for: a consumer that renders a blend
as a separate input-seeked invocation (input-side `-ss` rebases the
filter clock to 0) needs to know, per compiled fragment, whether that
rebasing can affect it. `not impl.timeline` answers a different
question and gets it wrong on three of the four filters that matter —
this property is the one to ask instead.

\*\*Tri-state, and a known `True` wins over an unknown step.\*\* One
step that certainly reads the clock makes the plan `True` even if
another step’s implementation never declared itself — a plan is not
“unknown” about the one thing it is sure of. Absent any certain
`True`, an unknown step poisons the answer to `None`: “every step
we could classify does not read the clock” is not “nothing here
reads the clock”, the same asymmetry [`has_unknown_costs`](_autosummary/looks.html.md#looks.LookPlan.has_unknown_costs) keeps
separate from [`total_cpu_seconds`](_autosummary/looks.html.md#looks.LookPlan.total_cpu_seconds).

#### *property* total_cpu_seconds *: [float](https://docs.python.org/3/builtins/functions.html#float)*

Sum with unknown coerced to `0.0` — a documented **lower bound**.

Total so sums compose. Read it beside [`unknown_step_count`](_autosummary/looks.html.md#looks.LookPlan.unknown_step_count), never
alone: the true cost is this *plus an unknown amount* spread over that
many steps.

#### *property* unknown_step_count *: [int](https://docs.python.org/3/builtins/functions.html#int)*

How many steps carry no cost at all.

### *exception* looks.LooksLicenceError

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

Base for every licence refusal.

### *exception* looks.LutError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A ramp or lattice that cannot produce a usable LUT.

### *class* looks.Materialised(path, key, hit)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One cube on disk, and whether this call is what put it there.

`hit` is reported rather than inferred because it is the only way a caller
can tell a cache that is working from one that is silently regenerating —
the file is identical either way, and only the clock differs.

### *exception* looks.MeasurementError

Bases: [`RuntimeError`](https://docs.python.org/3/builtins/exceptions.html#RuntimeError)

A measurement that could not be taken, or one that must not be compared.

### *exception* looks.MotionError

Bases: [`GeometryError`](_autosummary/looks.geometry.html.md#looks.geometry.GeometryError)

A path that cannot be compiled, or that would compile to a lie.

### *exception* looks.PipeError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A plan that cannot be arranged as a pipe, or not safely.

### *class* looks.PipePlan(segments, boundaries, source=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The whole arrangement, as data.

`boundaries` is the number of raw-frame crossings, which is the number
that costs — each one is a full decode and re-encode. It is reported after
folding, because counting runs before folding overstates it.

#### to_dict()

The whole pipe as a JSON-serialisable dict (`looks.pipe/v1`).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* looks.Placement(source, target, scale, crop=None, offset=None, rounding='exact_floor')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Scale the source to `scale`, take `crop` out, put it at `offset`.

`crop` and `offset` are `None` when that pass is a no-op, so a
backend emits nothing for it rather than an identity filter. That matters
for more than tidiness: an identity `scale` still resamples, and a chain
that resamples when it did not need to loses detail for free.

`rounding` is carried, not assumed — see the module docstring.

### Examples

```pycon
>>> p = placement(Size(641, 481), Size(1920, 1080), mode="fill")
>>> p.scale
Size(width=1920, height=1440)
>>> p.crop
Box(x=0, y=180, width=1920, height=1080)
>>> p.offset is None
True
```

#### *property* resamples *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether this placement actually changes the pixel grid.

### Examples

```pycon
>>> placement(Size(64, 36), Size(64, 36)).resamples
False
>>> placement(Size(64, 36), Size(128, 72)).resamples
True
```

### *exception* looks.PlanRefused

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A stored plan that may not be run as it stands. Never a warning.

### *class* looks.Policy(`*`, max_tier=Tier.COPYLEFT_TOOL, allow_field_restricted=frozenset({}), order=(Tier.PURE, Tier.PERMISSIVE, Tier.WEAK_COPYLEFT, Tier.COPYLEFT_TOOL, Tier.COPYLEFT_SHIPPED))

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A ceiling, plus the thing a ceiling deliberately cannot reach.

**\`\`max_tier\`\` is not the commercial-safe knob**, and saying so once here
is cheaper than the drift: every rung is commercially usable, so what
“commercial-safe only” means is `allow_field_restricted=frozenset()` —
already the default.

### Examples

```pycon
>>> Policy().max_tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
>>> Policy().admits(Tier.COPYLEFT_TOOL)
True
>>> Policy(max_tier=Tier.WEAK_COPYLEFT).admits(Tier.COPYLEFT_TOOL)
False
```

Off the ladder is off the ladder — no ceiling admits it:

```pycon
>>> Policy(max_tier=Tier.COPYLEFT_SHIPPED).admits(None)
False
```

#### admits(tier)

Whether the ceiling reaches `tier`. `None` is never admitted.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### allow_field_restricted *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[FieldOfUse](_autosummary/looks.licence.html.md#looks.licence.FieldOfUse)]*

Which field-of-use restrictions the caller has deliberately accepted.
Empty by default, and **never** widened by `max_tier`.

#### rank(tier)

Position on *this* policy’s ladder.

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### *class* looks.Ramp(stops)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Colours ordered by lightness — the whole specification of a gradient map.

#### stops

`(L*, rgb)` pairs, strictly increasing in `L*`, at least two.
`L*` outside a stop’s range clamps to the nearest end.

* **Type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]], [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### Examples

```pycon
>>> r = Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')])
>>> rgb_to_hex(r.at(50.0))
'#808080'
>>> rgb_to_hex(r.at(-10.0))     # clamps
'#000000'
```

#### at(level)

The ramp colour at `L*`, linearly interpolated, clamped at the ends.

### Examples

```pycon
>>> r = Ramp.from_hex([(0.0, '#000000'), (50.0, '#FF0000'), (100.0, '#FFFFFF')])
>>> rgb_to_hex(r.at(25.0))
'#800000'
>>> rgb_to_hex(r.at(75.0))
'#FF8080'
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### *property* darkest *: [float](https://docs.python.org/3/builtins/functions.html#float)*

`L*` of the darkest stop.

### Examples

```pycon
>>> Ramp.from_hex([(8.2, '#2E0C18'), (100.0, '#FEF0DC')]).darkest
8.2
```

#### *classmethod* from_hex(stops)

Build from `(L*, '#RRGGBB')` pairs.

### Examples

```pycon
>>> Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')]).stops[1][1]
(1.0, 1.0, 1.0)
```

* **Return type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### *classmethod* neutral(`*`, stops=32)

A ramp that is a true identity on greys.

\*\*A two-stop black-to-white ramp is NOT an identity, and that surprises
people.\*\* A ramp interpolates its stop colours in *sRGB* while indexing
on *L\**, and those two curves are not the same one: mid-grey sRGB 0.5
is L\* 53.39, so a naive `[(0, black), (100, white)]` ramp returns
sRGB 0.5339 for it. Measured through ffmpeg, that is an \*\*8/255 shift at
every lattice size\*\* — 17, 33 and 65 alike, which is how you know it is
systematic rather than interpolation error, and it peaks in the
midtones rather than the shadows.

This samples the inverse transfer instead, so greys survive. Use it as
the smoke test for any LUT pipeline: an identity that is not an identity
means the transfer or the lattice order is wrong.

### Examples

```pycon
>>> r = Ramp.neutral()
>>> rgb_to_hex(r.at(lightness((0.5, 0.5, 0.5))))
'#808080'
>>> rgb_to_hex(r.at(0.0)), rgb_to_hex(r.at(100.0))
('#000000', '#FFFFFF')
```

* **Return type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### to_dict()

A JSON-able form, for the cache key and for persisting a Look.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* looks.Reach(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

How far the implementation’s copyleft extends.

### *class* looks.Ref(key, default=<object object>)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A parameter that cannot be known until the clip is measured.

Serialised as `{"$ref": "flatten_scale", "default": 0.5}`. Per-parameter
on purpose: a diff shows exactly which knobs are clip-dependent, and a Ref
with no default that the probe does not answer **raises**.

Rejected alternative — a per-clip `variants` table. It is JSON-native and
would work, but it cannot express the design’s central rule (\*this parameter
must be measured, and there is no global fallback\*), because a missing entry
is either a `KeyError` or a silent fall-through to the base.

### Examples

```pycon
>>> Ref("flatten_scale").has_default
False
>>> Ref("flatten_scale", 0.5).has_default
True
```

#### *property* has_default *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether absence from the probe is tolerable.

#### resolve(probe, `*`, where='')

The value for this Ref, or raise.

### Examples

```pycon
>>> Ref("s", 0.5).resolve({})
0.5
>>> Ref("s").resolve({}, where="flatten.scale")
Traceback (most recent call last):
...
looks.spec.UnresolvedParameter: flatten.scale needs 's'...
```

* **Return type:**
  [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)

### *class* looks.Reframe(placement, backdrop=Solid())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A placement plus what fills the part of the target it does not cover.

This is the shape a `Look` stores: geometry is a spec, and a spec has to
say what the empty region contains, or two backends will disagree about it.

### Examples

```pycon
>>> r = reframe(Size(480, 850), Size(1280, 720))
>>> r.placement.offset, r.backdrop
((437, 0), Solid(rgb=(0, 0, 0)))
>>> reframe(Size(480, 850), Size(1280, 720), backdrop=Blurred()).backdrop
Blurred(sigma=15.0, dim=0.7)
```

### *exception* looks.RegistryError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A registration that would make a later refusal point at the wrong thing.

### *class* looks.Ripple(duration_s, amplitude=0.017578125, wavelengths=(0.14930555555555555, 0.057291666666666664), bloom=0.55)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A dream transition: the picture ripples, blooms and dissolves into the next.

Not a `TRANSITION_CURVES` name, because `xfade` cannot move a
pixel. It is two things the host already knows how to place, over one
window:

* [`dissolve`](_autosummary/looks.html.md#looks.Ripple.dissolve), an ordinary [`Transition`](_autosummary/looks.html.md#looks.Transition) for the host’s
  `xfade`, as for any other transition. It is `xfade`’s linear
  `fade`; the production this came from (issue #49) used a smoothstep
  blend, which no `TRANSITION_CURVES` name gives.
* [`effect()`](_autosummary/looks.html.md#looks.Ripple.effect), a single-input `ripple` effect, swelling from nothing
  at the window’s start to its peak at the middle of the fade and settling
  by its end. It compiles through [`looks.compile_look()`](_autosummary/looks.html.md#looks.compile_look) like any
  effect, so it carries a licence tier.

**Where the effect goes.** On the stream that holds *both* shots across the
window, the composite the dissolve produces, with `offset` the dissolve’s
start in *that stream’s own timeline*, after any `setpts` the host
applies. Two traps, both silent. A stream holding only the *incoming*
shot is the wrong one: `reeleehq/mixing`’s `_entrance` cross-fades a
cutaway from a transparent copy of itself, so its `xfade` output holds
the cutaway alone, and a ripple there would never move the outgoing scene.
In `mixing` the stream with both shots exists only after the overlay (a
post-overlay chain, the seam of reeleehq/mixing#115), with `offset=t0`.
And a host that cross-fades at offset 0 and then shifts the result with
`setpts` must pass the shifted start; the unshifted 0 runs the ripple on
the wrong frames.

**What it cannot do.** A window of about one frame period or less blends
nothing and ripples on at most one frame: call
[`check_visible()`](_autosummary/looks.html.md#looks.check_visible) on [`dissolve`](_autosummary/looks.html.md#looks.Ripple.dissolve) with the rate. The bloom’s blur
is sized from [`ClipSpec.height`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec) at compile
time, while the warp scales with the frame at run time, so compile against
the clip the effect will actually run on. The motion’s phases are counted
from the window’s start, so the same record is the same picture wherever
the window lands.

Sizes are fractions of the frame (`amplitude` of its width,
`wavelengths` of its height), so a look reads the same at any resolution;
the defaults are 18 px and 86/33 px at 1024x576, judged on real footage.

### Examples

```pycon
>>> r = Ripple(1.0)
>>> r.dissolve
Transition(duration_s=1.0, curve='fade')
>>> e = r.effect(offset=6.3)
>>> e.name, e.params["start_s"], e.params["duration_s"]
('ripple', 6.3, 1.0)
>>> r.to_dict()["kind"]
'ripple'
>>> Ripple.from_dict(r.to_dict()) == r
True
>>> Ripple(1.0, bloom=2)
Traceback (most recent call last):
...
looks.transition.TransitionError: ripple: bloom must be a number in [0, 1]; got 2
```

A stored cross-fade is not read as a ripple, nor a ripple as a fade:

```pycon
>>> Ripple.from_dict({"duration_s": 1.0, "curve": "fade"})
Traceback (most recent call last):
...
looks.transition.TransitionError: not a Ripple document...
>>> Transition.from_dict(r.to_dict())
Traceback (most recent call last):
...
looks.transition.TransitionError: not a Transition document...
```

#### *property* dissolve *: [Transition](_autosummary/looks.transition.html.md#looks.transition.Transition)*

The cross-fade the host runs between the two shots.

#### effect(`*`, offset)

The warp, for the stream that holds both shots across the window.

`offset` is the dissolve’s start in *that* stream’s own timeline: the
number passed to `xfade` ([`xfade_options()`](_autosummary/looks.html.md#looks.xfade_options)) when the effect runs
on `xfade`’s output directly, or the shifted start when the host
moves that output with `setpts` first (see the class docstring). The
warp’s peak then lands on the fade’s midpoint.

* **Return type:**
  [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)

#### *classmethod* from_dict(d)

A stored Ripple. An unknown key is refused, not ignored: a misspelt
`amplitde`, or a field from a newer version, would otherwise render
a different picture from the one stored.

* **Return type:**
  [`Ripple`](_autosummary/looks.transition.html.md#looks.transition.Ripple)

#### to_dict()

The transition as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.SchemaError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A serialised document this build cannot read.

### *class* looks.Size(width, height)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A pixel size. [`aspect`](_autosummary/looks.html.md#looks.Size.aspect) is width/height, never the other way round.

### Examples

```pycon
>>> Size(1920, 1080).aspect
1.7777777777777777
>>> Size(0, 10)
Traceback (most recent call last):
...
looks.geometry.GeometryError: a Size must be positive, got 0x10
```

#### *property* aspect *: [float](https://docs.python.org/3/builtins/functions.html#float)*

Width divided by height.

### *class* looks.Solid(rgb=(0, 0, 0))

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A flat colour behind the placed frame.

### Examples

```pycon
>>> Solid().rgb
(0, 0, 0)
```

### *class* looks.Span(start=None, end=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Seconds, relative to frame 0 **as the host’s decoder will see it**.

Says *where a look applies*. It never says where a cut is — that is the
caller’s, and the distinction is what keeps this package out of the EDL.

### Examples

```pycon
>>> Span(1.0, 3.5).duration
2.5
>>> Span(None, None).is_whole
True
>>> Span(3.0, 1.0)
Traceback (most recent call last):
...
looks.spec.SpecError: a Span must not end before it starts: 3.0 -> 1.0
```

#### *property* duration *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[float](https://docs.python.org/3/builtins/functions.html#float)]*

Length in seconds, or `None` when either end is open.

#### *property* is_whole *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether this span covers everything (both ends open).

### *exception* looks.SpanUnsupported

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

An `Effect.at` given to an implementation that cannot be gated.

### *exception* looks.SpecError

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

A Look or a plan that cannot mean what it says.

### *class* looks.Spread(choices, ratio, log_spread, dispersion, statistic, outside=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The answer: one choice per clip, and how consistent the set now is.

`ratio` is the headline — the same number the measured rule is quoted in,
so a caller can compare it against uniform’s 2.213x directly. It is
`exp(log_spread)` and the two are reported together because the first is
what a person reads and the second is what the solver minimised.

#### outside *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]* *= ()*

Clips the trim left outside the window. Empty under `full_range`.
Named rather than counted, because *which* clip could not be fixed is
the interesting half of the answer.

#### to_dict()

The spread as a JSON-serialisable dict (`looks.spread/v1`).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.StageOrderWarning

Bases: [`UserWarning`](https://docs.python.org/3/builtins/exceptions.html#UserWarning)

A Look puts an effect in a stage the catalogue measured as wrong.

### *class* looks.Step(`*`, effect, impl, tier, params=FrozenMap(), at=None, payload=FrozenMap(), cpu_seconds=None, metadata=FrozenMap())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One compiled operation. A tier appears here, read and not asserted.

`payload` is backend-shaped and the asymmetry is deliberate: an
`ffmpeg` payload is fully inspectable (read a stored plan and see the
exact filtergraph), while `frame` and `external` payloads are only
*nameable*.

\*\*A payload names a registry key, never a `module:attr` import path.\*\* A
plan is a document, documents arrive from places, and a document that can
name `os:system` is a remote-code-execution primitive wearing a schema
tag.

`cpu_seconds` is `None` for unknown, **never zero**.

### Examples

```pycon
>>> from looks.licence import terms_for
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0])
>>> from looks.licence import Tier
>>> s = Step(effect="lut3d", impl=impl, tier=Tier.WEAK_COPYLEFT,
...          payload={"filter": "lut3d=look.cube"})
>>> s.payload["filter"]
'lut3d=look.cube'
>>> s.cpu_seconds is None            # unknown, not free
True
```

An impl that declares it does not read the clock stays that way — gate
it to a span and it does, regardless (issue #17, the question
`ImplRef.timeline` looks like but is not):

```pycon
>>> from dataclasses import replace
>>> static = replace(s, impl=replace(impl, time_varying=False))
>>> static.time_varying
False
>>> replace(static, at=Span(1.0, 2.0)).time_varying
True
```

An impl that never declared it reads as **unknown**, not `False`:

```pycon
>>> s.time_varying is None
True
```

#### *property* time_varying *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[bool](https://docs.python.org/3/builtins/functions.html#bool)]*

Whether this compiled fragment reads the clock (issue #17).

Not `not self.impl.timeline` — that field means “can be gated to a
span”, which is close to the *inverse* of this question: the one
genuinely clock-reading implementation registered today
(`motion.ffmpeg.crop`, whose `zoompan`/`crop` expressions
reference `in_time`) has **no** timeline support, while every static
grade has it and never reads the clock.

**Tri-state.** A span that actually bounds something is a *certain*
`True` regardless of what the implementation declares — it compiles
with `enable='between(t,...)'` no matter what — using the same
predicate [`looks.ffmpeg.gated()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.gated) uses to decide whether to emit
one ([`Span.is_whole`](_autosummary/looks.html.md#looks.Span.is_whole), so the two never drift apart). Absent
that, the answer is exactly [`ImplRef.time_varying`](_autosummary/looks.html.md#looks.ImplRef.time_varying), unknown
included: an implementation that never declared it does not become
“does not read the clock” just because no span was given either.

### *class* looks.Target(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What a Look’s parameters resolve **against** — RULE N.

- `EXTERNAL` — a fixed target outside the material: a delivery
  contract, a reference palette, a colour conform. One clip’s probe answers
  it, and [`resolve()`](_autosummary/looks.html.md#looks.resolve) serves it.
- `SET_RELATIVE` — the target *is the set’s own distribution*. The
  answer for one clip depends on every other clip, so only
  [`resolve_across()`](_autosummary/looks.html.md#looks.resolve_across) can serve it and [`resolve()`](_autosummary/looks.html.md#looks.resolve) **raises**.

That refusal is the measured lesson as a type: normalising the OUTPUT across
sources is not a thing you can compute from one clip.

The field is `target` and **not** `intent="style"|"grade"`: a colour
conform is a *normalisation* whose target is external and fixed, and under a
style/grade wording it would have to be mislabelled.

### *class* looks.Terms(`*`, provider, realisation, spdx, coupling, component='code', conveyance=Conveyance.UNKNOWN, field_of_use=FieldOfUse.UNKNOWN, reach=None, patents=(), conditions=(), prohibition=None, contradiction=None, verified=True, evidence=(), note='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What one component declares about itself. **Terms, never a tier.**

Keyed on `(provider, realisation, component)`. `realisation` is \*how
you obtain it\* — `"system"` found on PATH, `"pypi:<dist>"` conveyed by
a distribution, `"weights:<repo>"`, `"hosted:<name>"` — because that is
what makes `Conveyance.CONVEYS` expressible at all: one row per way
of getting a thing, not one row per thing. `component` is what separates
a package’s own code from the binary in its wheel, and a model’s code from
its weights: `animegan2-pytorch` is MIT code over weights with no licence
at all, and a metadata scan gets that exactly backwards.

Every default that could be a guess refuses instead: an undeclared
`conveyance` or `field_of_use` is `UNKNOWN`.

#### conditions *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

Conditions carried as data rather than adjudicated — a revenue
threshold, a share-alike duty, a hardware floor.

#### contradiction *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

The artifact’s own statements disagree. Refuses as UNKNOWN — looks
reports the disagreement and does not decide which statement is true.

#### *property* key *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

`(provider, realisation, component)`.

#### prohibition *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

the terms grant this use to nobody
(FFmpeg’s “nonfree and unredistributable”), or to nobody here (a
territorial exclusion). Not a rung and not a field-of-use opt-in.

* **Type:**
  A recorded, unliftable prohibition

#### reach *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[Reach](_autosummary/looks.licence.html.md#looks.licence.Reach)]*

Override the [`Reach`](_autosummary/looks.html.md#looks.Reach) derived from `spdx`. Requires a
`note`, because an unexplained override silently makes a row the
most permissive of its available readings — which is how a compound
`"Apache-2.0 AND GPL-3.0-or-later"` row once classified PERMISSIVE.

#### *property* resolved_reach *: [Reach](_autosummary/looks.licence.html.md#looks.licence.Reach)*

The declared reach, or the one `reach_of()` derives.

### Examples

```pycon
>>> t = Terms(provider="p", realisation="system",
...           spdx="GPL-2.0-or-later", coupling=Coupling.SUBPROCESS)
>>> t.resolved_reach
<Reach.PROGRAM: 'program'>
```

#### verified *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

`False` refuses as UNKNOWN. A row that is recorded but not established
is not a fact, and “do not cite as fact” has to be executable to hold.

### *class* looks.Tier(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

A rung on a ladder that is **policy, not fact**.

Deliberately a plain [`enum.Enum`](https://docs.python.org/3/library/enum.html#enum.Enum) with no ordering of its own, so
`<` cannot silently mean the shipped ladder when a caller supplied a
different one. Ranking goes through [`Policy.rank()`](_autosummary/looks.html.md#looks.Policy.rank).

|   rung | tier               | obligation                                                                        |
|--------|--------------------|-----------------------------------------------------------------------------------|
|      0 | `PURE`             | none — nothing external is reached                                                |
|      1 | `PERMISSIVE`       | notice retention on conveyance                                                    |
|      2 | `WEAK_COPYLEFT`    | notice + relink; dynamic linkage only                                             |
|      3 | `COPYLEFT_TOOL`    | none on your code; a prohibition on a *future*<br/>act, namely conveying the tool |
|      4 | `COPYLEFT_SHIPPED` | full source-offer duty, inherited downstream                                      |

Rungs 3 and 4 are ordered by obligation-inclusion, unambiguously. Rungs 2
and 3 are **not**: in-process LGPL and subprocess GPL impose different
duties, not more and fewer.

### *class* looks.Transition(duration_s, curve='fade')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

How a shot blends in from its predecessor.

A record rather than a bare float, so the curve — and anything after it — is
an additive field rather than another shape change on something already
serialised.

The transition belongs to the shot it is *on*: it annotates that shot’s
**entrance**. `muvid`’s EDL keeps it that way so spans stay one per span, and
the reasoning for that invariant stays there — this is the vocabulary, not
the edit model.

### Examples

```pycon
>>> Transition(0.5)
Transition(duration_s=0.5, curve='fade')
>>> Transition(0.5, 'circleopen').curve
'circleopen'
```

A name outside the vocabulary is refused here, not by ffmpeg later:

```pycon
>>> Transition(0.5, 'starwipe')
Traceback (most recent call last):
...
looks.transition.TransitionError: 'starwipe' is not a transition this
package offers...
```

And a duration that cannot be a transition:

```pycon
>>> Transition(0.0)
Traceback (most recent call last):
...
looks.transition.TransitionError: a transition needs a positive
duration; got 0.0...
```

#### *property* dissolve *: [Transition](_autosummary/looks.transition.html.md#looks.transition.Transition)*

itself. Shared with [`Ripple`](_autosummary/looks.html.md#looks.Ripple), so a
host reads `t.dissolve` whatever kind of transition it was handed.

```pycon
>>> t = Transition(0.5)
>>> t.dissolve is t
True
```

* **Type:**
  The cross-fade the host runs

#### effect(`*`, offset)

The warp to add to the composite: `None`, a plain cross-fade has none.

Shared with [`Ripple.effect()`](_autosummary/looks.html.md#looks.Ripple.effect), so a host asks `t.effect(offset=t0)`
without an `isinstance` check.

```pycon
>>> Transition(0.5).effect(offset=1.0) is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)]

#### *classmethod* from_dict(d)

Rebuild a transition from [`to_dict()`](_autosummary/looks.html.md#looks.Transition.to_dict) output; `TransitionError` for another kind.

* **Return type:**
  [`Transition`](_autosummary/looks.transition.html.md#looks.transition.Transition)

#### to_dict()

The transition as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.TransitionError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A transition that cannot be honoured as asked.

### *exception* looks.UnknownFilter

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A filter name that is not in any known universe.

Raised rather than ignored, because [`needs_gpl()`](_autosummary/looks.html.md#looks.needs_gpl) is an
**allowlist-by-absence**: a name it does not recognise carries no gate, so
silently returning “not GPL” for a typo, a wrong case, a filter from a newer
ffmpeg, or one an extraction never enumerated is a *computed* false
permission — at exactly the point the licence tier enters. That is the one
direction this package may never fail in.

### *exception* looks.UnknownImpl

Bases: [`RegistryError`](_autosummary/looks.registry.html.md#looks.registry.RegistryError)

A plan names an implementation this process does not have.

### *exception* looks.UnresolvedParameter

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A [`Ref`](_autosummary/looks.html.md#looks.Ref) the probe did not answer, and which has no default.

Deliberately a refusal rather than a fallback. The measured lesson: one
global flattening scale made the softest of three sources softer still
(46 -> 38, against 35 -> 72 and 117 -> 114), so it became the softest thing
on screen. A silent global fallback is exactly that mistake, re-armed.

### *class* looks.Verdict(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Which region of the axis space the terms landed in.

`ON_LADDER` is **not** “admitted”. [`classify()`](_autosummary/looks.html.md#looks.classify) locates terms; it
does not apply a ceiling, and reading `ON_LADDER` as permission is the
false-permission direction. [`check()`](_autosummary/looks.html.md#looks.check) is what admits or refuses.

The other three are the regions no `max_tier` reaches, kept apart because
their remedies genuinely differ: raise the ceiling, no opt-in exists, a
separate opt-in, supply evidence.

### *class* looks.Window(x, y, w, h)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A concrete [`WindowLike`](_autosummary/looks.html.md#looks.WindowLike), for callers who do not already have one.

```pycon
>>> Window(0.25, 0.25, 0.5, 0.5)
Window(x=0.25, y=0.25, w=0.5, h=0.5)
```

The whole frame is the identity window:

```pycon
>>> Window.full()
Window(x=0.0, y=0.0, w=1.0, h=1.0)
```

#### *classmethod* full()

The window covering the whole frame.

* **Return type:**
  [`Window`](_autosummary/looks.motion.html.md#looks.motion.Window)

### *class* looks.WindowLike(\*args, \*\*kwargs)

Bases: [`Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol)

Burns’ convention: normalised, top-left origin, window fractions.

Structural on purpose — `burns.Rect` satisfies it without `looks`
importing `burns`, and so does anything else a caller already has.

### looks.assert_flicker_free(chain, \*\*kwargs)

Raise unless `chain` provably cannot flicker.

\*\*What a pass means, precisely: the probes could not make this effect
depend on anything they varied.\*\* It is not a proof of frame independence —
a temporal filter whose memory reaches beyond the frames sampled would
pass. For an effect whose class
matters, pair this with the structural argument (a stateless per-pixel
lookup cannot depend on anything else) or with a declared class this
function is used to *falsify*.

An `UNDETERMINED` verdict **raises**: “we could not tell” must not be
reported as “it cannot”, which is the same unknown-is-a-refusal rule the
licence tier follows, applied to the other guarantee this package makes.

* **Raises:**
  [**AssertionError**](https://docs.python.org/3/builtins/exceptions.html#AssertionError) – The chain can flicker, or could not be shown not to.
* **Return type:**
  [`DependencyReport`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.DependencyReport)

### looks.assess(terms, `*`, order=(Tier.PURE, Tier.PERMISSIVE, Tier.WEAK_COPYLEFT, Tier.COPYLEFT_TOOL, Tier.COPYLEFT_SHIPPED), today=None)

Assess a provider made of several components: **the worst one wins.**

Deliberately *not* a per-axis join. Join OpenCV’s Apache-2.0 in-process C++
with the GPL ffmpeg conveyed in the same wheel and you get “we link a GPL
program in-process” — a chimera true of neither component, which then
classifies FORBIDDEN. Each component keeps its own row, the caller sees
which half is the problem, and [`check()`](_autosummary/looks.html.md#looks.check) applies the ceiling to \*\*every
part\*\*, so `order` only decides which component gets named first.

### Examples

```pycon
>>> code = Terms(provider="moviepy", realisation="pypi:moviepy",
...              spdx="MIT", coupling=Coupling.IN_PROCESS,
...              conveyance=Conveyance.CONVEYS,
...              field_of_use=FieldOfUse.UNRESTRICTED)
>>> shipped = Terms(provider="moviepy", realisation="pypi:moviepy",
...                 component="transitive", spdx="GPL-2.0-or-later",
...                 coupling=Coupling.SUBPROCESS,
...                 conveyance=Conveyance.CONVEYS,
...                 field_of_use=FieldOfUse.UNRESTRICTED)
>>> classify(code).tier
<Tier.PERMISSIVE: 'permissive'>
>>> assess([code, shipped]).tier
<Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>
>>> len(assess([code, shipped]).parts)
2
```

* **Return type:**
  [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)

### looks.assess_ffmpeg_chain(filters, `*`, env, realisation='system', today=None)

The licence position of a filter chain on one probed binary.

Joins the two things [`looks.environment`](_autosummary/looks.environment.html.md#module-looks.environment) already answers — what the
binary’s `-L` says, and which filters FFmpeg gates behind
`--enable-gpl` — without restating either.

Three rules, in the order they bite:

1. **A nonfree build is refused first**, before any ceiling comparison.
2. \*\*A GPL-gated filter does not raise the tier; the binary already has
   it.\*\* Every filter in a GPL build is reached through a GPL program, so
   the chain’s position is the *binary’s* rung. What the gated filters
   change is the *reason*, which the refusal message needs: an `eq` look
   does not merely cost more obligations, it does not exist on an LGPL
   build at all.
3. **A disagreement between the two authorities refuses.** A binary whose
   `-L` says LGPL while it carries filters FFmpeg gates behind
   `--enable-gpl` is contradicting itself, exactly as `av` does, and
   `looks` reports the disagreement rather than picking a side.

Availability is reported, never refused here: a filter absent from the
declared environment is a compile-time refusal (it is the *stronger* check,
catching `--disable-filter=eq` on a GPL build, which no tier table can),
and that refusal belongs to the compiler. It arrives as an advisory.

* **Raises:**
  [**UnknownFilter**](_autosummary/looks.environment.html.md#looks.environment.UnknownFilter) – A name that is not an ffmpeg filter.
      Deliberately not swallowed: this function reports a name carrying
      no gate as GPL-free, so an unrecognised one would be a *computed*
      false permission at the licence tier’s entry point.
* **Return type:**
  [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)

### Examples

```pycon
>>> gpl = FfmpegEnv(path='/opt/homebrew/bin/ffmpeg',
...                 licence=Licence.GPL3,
...                 filters=frozenset({'lut3d', 'lutrgb', 'eq'}))
>>> a = assess_ffmpeg_chain(['lut3d', 'lutrgb'], env=gpl)
>>> a.tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

The Que Calor chain is LGPL-clean, so the same chain on an LGPL build
is two rungs lower — and the grade filter everyone reaches for is not:

```pycon
>>> lgpl = FfmpegEnv(path='/usr/local/bin/ffmpeg-lgpl',
...                  licence=Licence.LGPL21,
...                  filters=frozenset({'lut3d', 'lutrgb'}))
>>> assess_ffmpeg_chain(['lut3d', 'lutrgb'], env=lgpl).tier
<Tier.WEAK_COPYLEFT: 'weak_copyleft'>
>>> assess_ffmpeg_chain(['eq'], env=gpl).reasons[0]
"it reaches filters FFmpeg gates behind --enable-gpl: ('eq',)"
```

### looks.audit(plan, `*`, policy=None, registry=None)

Re-check a plan against its own declared ceiling. Raises, or returns None.

Call this on any plan that crossed a boundary — read from a file, received
over a wire, replayed from a graph. It answers one question: \*may this run
here, now, as it stands?\*

Nothing the plan says about its own position is believed. Each step’s tier
is re-derived from the implementation’s `terms` and compared to what the
step claims; a disagreement is a refusal naming the step, not a field to
refresh.

* **Parameters:**
  * **policy** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)]) – The ceiling to check against. Defaults to the plan’s own —
    which is the right default and the weaker check, since a plan
    carrying a permissive policy vouches for itself. Pass your own to
    ask whether it may run under *your* ceiling.
  * **registry** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)]) – Which implementations exist here.
* **Raises:**
  * [**PlanRefused**](_autosummary/looks.html.md#looks.PlanRefused) – If a step names an implementation this process lacks, or
        one whose `impl_version` has moved, or one whose stored tier
        disagrees with its terms.
  * [**LooksLicenceError**](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError) – If a step exceeds the ceiling.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.blended_frames(transition, fps, `*`, offset=None)

How many frames will be a mixture of the two shots.

\*\*This is a GUARANTEED MINIMUM unless you pass `offset``**, and that is not
a hedge — the count genuinely depends on where the transition starts. A
frame blends when its time ``k/fps` falls strictly inside
`(offset, offset + duration)`; an open interval of length `D` contains at
least `ceil(D) - 1` integers and at most `floor(D)`, and which one you
get is decided by the offset’s fractional position. Measured against ffmpeg:
0.10 s at 30 fps blends **2** frames at `offset=0.5` and **3** at
`offset=0.42`.

An earlier version returned `floor(D) - 1` and described it as the count.
That is below the true minimum whenever `D` is not an integer, so it
under-reported — the safe direction for [`is_hard_cut()`](_autosummary/looks.html.md#looks.is_hard_cut), but it
contradicted this module’s own measured table (0.04 s at 30 fps blends 1
frame; the formula said 0) and the tests never noticed because every row in
the parametrisation sat where the two formulas happen to agree.

```pycon
>>> blended_frames(Transition(0.30), 30)          # at least
8
>>> blended_frames(Transition(0.30), 30, offset=0.5)   # exactly
8
>>> blended_frames(Transition(0.10), 10)
0
>>> blended_frames(Transition(0.10), 30, offset=0.5)
2
>>> blended_frames(Transition(0.10), 30, offset=0.42)
3
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### looks.cache_dir(into=None)

Where cubes are kept, resolved in one place.

`into` wins, then `$LOOKS_CACHE_DIR`, then the platform cache directory.
The directory is created if absent — a cache that refuses to exist is not a
cache.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### looks.check(assessment, policy, subject, `*`, alternatives=())

Raise unless `policy` admits `assessment`. Returns `None` on pass.

Every component is checked, loudest first, so a composite can never admit
something one of its parts would not — and so the message names the
component that is actually the problem.

A refusal message names, in order: the subject, the tier it needs, the
ceiling in force, *why* (the resolved provider and the dated observations
that decided it), how to opt in, and any lower-tier alternative. A refusal
that only says no is the one people remove.

* **Parameters:**
  * **assessment** ([`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)) – From [`classify()`](_autosummary/looks.html.md#looks.classify) or [`assess()`](_autosummary/looks.html.md#looks.assess).
  * **policy** ([`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)) – The ceiling in force, plus any field-of-use opt-in.
  * **subject** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – What is being refused — an effect name, an implementation id.
  * **alternatives** ([`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Lower-tier implementations of the same capability, named
    in the message.
* **Raises:**
  * [**LicenceForbidden**](_autosummary/looks.html.md#looks.LicenceForbidden) – Off the ladder permanently; no opt-in exists.
  * [**LicenceUnknown**](_autosummary/looks.html.md#looks.LicenceUnknown) – Undeterminable, unverified, or self-contradictory.
  * [**LicenceFieldRestricted**](_autosummary/looks.html.md#looks.LicenceFieldRestricted) – Restricted purpose, and no opt-in was given.
  * [**LicenceCeilingExceeded**](_autosummary/looks.html.md#looks.LicenceCeilingExceeded) – On the ladder, above the ceiling.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### Examples

```pycon
>>> ffmpeg = classify(Terms(
...     provider="ffmpeg", realisation="system", component="binary",
...     spdx="GPL-3.0-or-later", coupling=Coupling.SUBPROCESS,
...     conveyance=Conveyance.FINDS,
...     field_of_use=FieldOfUse.UNRESTRICTED))
>>> check(ffmpeg, DFLT_POLICY, "effect 'gamma'") is None
True
>>> check(ffmpeg, Policy(max_tier=Tier.WEAK_COPYLEFT), "effect 'gamma'")
Traceback (most recent call last):
    ...
looks.licence.LicenceCeilingExceeded: ...
```

The refusal says what it is protecting against, and what to do:

```pycon
>>> try:
...     check(ffmpeg, Policy(max_tier=Tier.WEAK_COPYLEFT), "'gamma'",
...           alternatives=["gamma.ffmpeg.lutyuv"])
... except LicenceCeilingExceeded as e:
...     print(str(e).splitlines()[0])
'gamma' needs tier COPYLEFT_TOOL; the ceiling in force is WEAK_COPYLEFT.
```

### looks.check_visible(transition, fps, `*`, offset=None)

Raise unless the transition will actually be seen.

Call it when the rate is known. A transition that blends nothing is not a
subtle transition — it is a cut, and a record saying otherwise is the kind
of quiet disagreement between plan and picture this package exists to
prevent.

```pycon
>>> check_visible(Transition(0.30), 30)
>>> check_visible(Transition(0.05), 10)
Traceback (most recent call last):
...
looks.transition.TransitionError: a 0.05 s transition at 10 fps blends 0
frames...
```

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.classify(terms, `*`, today=None)

Locate `terms` in the axis space. Applies **no** ceiling.

The branch order is the design, and two things about it are load-bearing.

**A field-restricted assessment still carries its ladder rung.** Dropping
it is how the first version of this design let `Policy(max_tier=PURE,
allow_field_restricted={NON_COMMERCIAL})` admit a subprocess GPL-3
conveying provider: the opt-in was honoured, there was no tier left, and
the ceiling test never ran.

\*\*Record-level unknowns come before the region checks; axis-level unknowns
come after the field check.\*\* If the record cannot be trusted at all — it
is unverified, or the artifact contradicts itself — nothing may be
concluded from its axes. But a row whose reach is unreadable while its
field of use is plainly non-commercial is more usefully refused as
field-restricted, and nothing leaks: opting into that field leaves
`tier is None`, and the ceiling test refuses it as unknown.

### Examples

```pycon
>>> ffmpeg = Terms(provider="ffmpeg", realisation="system",
...                component="binary", spdx="GPL-3.0-or-later",
...                coupling=Coupling.SUBPROCESS,
...                conveyance=Conveyance.FINDS,
...                field_of_use=FieldOfUse.UNRESTRICTED)
>>> a = classify(ffmpeg)
>>> a.verdict, a.tier
(<Verdict.ON_LADDER: 'on_ladder'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>)
```

A field-restricted row keeps its rung, which is what the ceiling test
needs after an opt-in is honoured:

```pycon
>>> nc = Terms(provider="m", realisation="weights:m", component="weights",
...            spdx="GPL-3.0-or-later", coupling=Coupling.SUBPROCESS,
...            conveyance=Conveyance.CONVEYS,
...            field_of_use=FieldOfUse.NON_COMMERCIAL)
>>> classify(nc).verdict, classify(nc).tier
(<Verdict.FIELD_RESTRICTED: 'field_restricted'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)
```

Unknown is a refusal, and it is a *different* refusal:

```pycon
>>> classify(Terms(provider="x", realisation="pypi:x",
...                spdx="LicenseRef-nobody-wrote-one",
...                coupling=Coupling.IN_PROCESS,
...                conveyance=Conveyance.CONVEYS)).verdict
<Verdict.UNKNOWN: 'unknown'>
```

* **Return type:**
  [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)

### looks.classify_dependency(chain, `*`, ffprobe='ffprobe', timeout=120.0)

Measure what `chain` depends on.

* **Parameters:**
  * **chain** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – An ffmpeg filter chain, as it would appear in `-vf`.
  * **ffprobe** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Binary name or path.
  * **timeout** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Seconds per probe.
* **Return type:**
  [`DependencyReport`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.DependencyReport)

### Examples

```pycon
>>> classify('lut3d=look.cube').dependency
<Dependency.INDEPENDENT: 'independent'>
>>> classify('normalize').can_flicker
True
```

### looks.color_range(source, `*`, ffprobe='ffprobe', timeout=30.0)

What range `source` **declares**, with `untagged` as a real answer.

Not “probably limited”. ffmpeg writes untagged files by default, so the
untagged case is the normal one, and treating it as limited is an
assumption the caller should get to see rather than inherit.

* **Return type:**
  [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'limited'`, `'full'`, `'untagged'`]

### looks.compare(a, b)

Raise [`Incomparable`](_autosummary/looks.html.md#looks.Incomparable) unless `a` and `b` can be compared.

Call this before any arithmetic that puts two measurements in the same
expression. It is cheap, and the failure it prevents is silent.

### Examples

```pycon
>>> base = dict(instrument='ffmpeg-8.1/siti', luma_space='coded_y',
...             sample_spec='uniform:5', n_frames=5)
>>> a = ClipStats(source_id='c01', stage='post_effect', **base)
>>> b = ClipStats(source_id='c02', stage='post_effect', **base)
>>> compare(a, b)
```

Different stages are the mistake the whole module exists to prevent:

```pycon
>>> c = ClipStats(source_id='c02', stage='source', **base)
>>> compare(a, c)
Traceback (most recent call last):
...
looks.measure.Incomparable: 'c01' and 'c02' were measured differently
and cannot be compared: stage 'post_effect' vs 'source'...
```

So is a different luma space, and this one is the 29x trap:

```pycon
>>> d = ClipStats(source_id='c02', stage='post_effect',
...               instrument='ffmpeg-8.1/siti', luma_space='bgr2gray',
...               sample_spec='uniform:5', n_frames=5)
>>> compare(a, d)
Traceback (most recent call last):
...
looks.measure.Incomparable: ...luma_space 'coded_y' vs 'bgr2gray'...
```

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.compile_look(look, `*`, clip=None, env=None, policy=None, probe={}, registry=None, assume_color_space=None)

Compile a Look into a plan. No process is started and no file is written.

* **Parameters:**
  * **look** ([`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)) – What was asked for. Portable data.
  * **clip** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ClipSpec`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec)]) – What it is being applied to. Needed by any effect whose answer
    depends on the frame — its absence is only an error if an effect
    asks for it. Its `pix_fmt` is what the first step receives, and
    what each later one receives as far as bit depth goes while every
    step before it keeps depth (`EffectRegistry.register`’s
    `keeps_depth`) and the format is one measured to survive that
    ([`looks.params.DEPTH_CARRIED_FORMATS`](_autosummary/looks.params.html.md#looks.params.DEPTH_CARRIED_FORMATS)). Those steps’ parameters are checked against it:
    a `curves` whose x-points share one code value is refused
    (issues #33, #52).
  * **env** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)]) – Which binary. When given, an implementation whose filters this
    build lacks is dropped from selection rather than discovered at
    run time.
  * **policy** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)]) – The ceiling. Defaults to the Look’s own.
  * **probe** ([`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]) – Measurements that [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) parameters resolve
    against.
  * **registry** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)]) – Which implementations exist. Defaults to
    [`looks.registry.REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY).
  * **assume_color_space** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Rule 22’s escape. The colour space (a
    `ClipSpec.color_space` name such as `"bt709"`) to declare when
    the clip does not say; it is recorded on the plan’s clip
    (`color_assumed`) and so moves `plan_hash`. Ignored when the
    clip declares its own.
* **Warns:**
  **looks.stages.StageOrderWarning** – If the Look departs from the canonical
  stage order. It is never reordered, and never a refusal unless the
  caller escalates the warning.
* **Return type:**
  [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan)
* **Returns:**
  A [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan) holding no live callables — the runner
  resolves each step’s code from the registry by key.
* **Raises:**
  * [**CompileError**](_autosummary/looks.html.md#looks.CompileError) – If a step only takes RGB and the clip’s colour space is
        undeclared (rule 22) and not assumed. ffmpeg would pick a matrix
        for it, and on some builds picks wrongly.
  * [**CompileError**](_autosummary/looks.html.md#looks.CompileError) – If an effect’s parameters are refused by its schema,
        and a step the clip’s depth reaches also against `clip.pix_fmt`.
  * [**CompileError**](_autosummary/looks.html.md#looks.CompileError) – If an effect has no admissible implementation. The
        message says which constraint emptied the pool, because “no
        implementation available” alone is the least useful refusal in the
        package.
  * [**LooksLicenceError**](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError) – If the selected implementation exceeds
        the ceiling. Selection already filters by policy, so this fires
        only when nothing admissible existed.

### looks.compile_motion(keyframes, `*`, output=None, fps=None, aspect_tolerance=1e-06, oversample=1, source=None)

A camera path to an ffmpeg fragment, filter chosen by what the path does.

The one entry point. Which filter is not a caller’s decision, because it is
not a matter of taste — it follows from whether the window’s size varies,
and getting it wrong is a configure-time error or a silent retime.

A static window needs no clock:

```pycon
>>> compile_motion([Keyframe(0, Window(0, 0, 0.5, 0.5))])
"crop=w='iw*0.5':h='ih*0.5':x='iw*0':y='ih*0'"
```

A pan compiles to `crop` and needs nothing else:

```pycon
>>> print(compile_motion([
...     Keyframe(0.0, Window(0.0, 0.0, 0.5, 1.0)),
...     Keyframe(2.0, Window(0.5, 0.0, 0.5, 1.0)),
... ]))
setpts=PTS-STARTPTS,crop=w='iw*0.5':h='ih*1':x='iw*(0+(0.5)*min(max((t-0)/2,0),1))':y='ih*0'
```

A pan given a delivery size is scaled to it, because `crop` otherwise
emits the window’s own odd-numbered pixel size and the encoder refuses:

```pycon
>>> compile_motion(
...     [Keyframe(0.0, Window(0.0, 0.0, 0.5, 1.0)),
...      Keyframe(2.0, Window(0.5, 0.0, 0.5, 1.0))],
...     output=Size(1280, 720),
... ).endswith(",scale=1280:720")
True
```

A zoom compiles to `zoompan`, and must be told the delivery size and the
source’s rate:

```pycon
>>> fragment = compile_motion(
...     [Keyframe(0, Window.full()), Keyframe(3, Window(0.1, 0.1, 0.8, 0.8))],
...     output=Size(1280, 720), fps=25,
... )
>>> fragment.startswith("zoompan=d=1:s=1280x720:fps=25:")
True
```

A zooming path whose windows are not the source’s shape — the Ken Burns
case, a 4:3 still delivered at 16:9 — is **reframed** rather than refused:
a static crop to the windows’ aspect is emitted first, and the motion runs
inside it. See [`reframe()`](_autosummary/looks.html.md#looks.reframe).

```pycon
>>> compile_motion(
...     [Keyframe(0.0, Window(0.0, 0.2, 1.0, 0.5)),
...      Keyframe(2.0, Window(0.1, 0.3, 0.8, 0.4))],
...     output=Size(1920, 1080), fps=25,
... ).startswith("crop=")
True
```

A slow move can be **oversampled** (looks#84): both filters round their window to whole
input pixels, so a move under a pixel per frame judders. `oversample="auto"` puts a
`scale` ahead of the filter when some moving segment is slow, by the smallest whole
number that brings each step under half an output pixel, or as near as an input
`MAX_AUTO_OVERSAMPLE` times the delivery size gets. A whole number asks for an
input of about that many times the delivery size, slow or not, and nothing is added
when the source already has it. The enlarged input is what it costs.

Give `source`, the size of the incoming frame, when it is known: “slow” is then
judged in its own pixels rather than taking it to be about the delivery size.

The default is `1` (off) for now: the scale makes even an unmoved frame differ
slightly from the source, and consumers assert on the fragment’s shape.

On 4:2:0 input both filters round to EVEN pixels (measured on 9.0.1: 24 px over 48
frames is 23 steps on `yuv444p` and 11 on `yuv420p`). An oversampled pan asks
`crop` for `exact`; `zoompan` has no such option, so a zoom’s steps are twice
what `"auto"` counts on, and a larger number helps.

```pycon
>>> push = [Keyframe(0, Window.full()), Keyframe(10, Window(0.035, 0.035, 0.93, 0.93))]
>>> slow = compile_motion(
...     push, output=Size(1920, 1080), fps=24, oversample="auto", source=Size(1920, 1080)
... )
>>> slow.startswith("scale=iw*3:ih*3:flags=bicubic,zoompan=")
True
```

A pan is oversampled only when it has an `output` to come back down to; `"auto"`
also needs `fps` to tell how slow it is, and leaves the pan alone without them.

* **Raises:**
  [**MotionError**](_autosummary/looks.html.md#looks.MotionError) – If a zoom is asked for without `output` and `fps`.
      They are not defaultable: `zoompan`’s own `fps` default retimes
      the clip, and there is no honest guess for a delivery size. Also if
      `oversample` is neither `"auto"` nor a positive whole number, or
      forces a factor on a pan that has no `output`.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.crop_fragment(keyframes)

A path of constant window size, compiled to `crop`.

Normalised fractions become pixels only once the source dimensions are
known, and the only thing that knows them is ffmpeg — hence `iw`/`ih`
rather than arithmetic here. That is what makes the fragment
resolution-independent and input-index-free, which is what lets a consumer
splice it into a filter string it already owns.

```pycon
>>> crop_fragment([Keyframe(0, Window(0.25, 0.1, 0.5, 0.5))])
"crop=w='iw*0.5':h='ih*0.5':x='iw*0.25':y='ih*0.1'"
```

A moving window gets its clock reset, and only then:

```pycon
>>> print(crop_fragment([
...     Keyframe(0, Window(0, 0, 0.5, 1)),
...     Keyframe(2, Window(0.5, 0, 0.5, 1)),
... ]))
setpts=PTS-STARTPTS,crop=w='iw*0.5':h='ih*1':x='iw*(0+(0.5)*min(max((t-0)/2,0),1))':y='ih*0'
```

* **Raises:**
  [**MotionError**](_autosummary/looks.html.md#looks.MotionError) – If the window’s size varies. `crop`’s `w`/`h` do not
      accept `t` — the filter refuses to configure — so this is not a
      missing feature that could be added later.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cube_file(spec, `*`, size=33, title='looks_gradient_map', into=None)

Ensure the cube for `spec` exists on disk, and say where.

Idempotent and safe to call concurrently. The second caller finds the file
the first one wrote; a caller racing another mid-write finds either the
complete previous file or the complete new one, never a partial.

* **Parameters:**
  * **size** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – The lattice size. Part of the address — a 17-cube and a 33-cube of
    one ramp are different files.
  * **title** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Written into the file’s first line, and therefore into the
    address. See [`looks.lut.cube_key()`](_autosummary/looks.lut.html.md#looks.lut.cube_key).
  * **into** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path), [`None`](https://docs.python.org/3/builtins/constants.html#None)]) – The cache directory. Defaults to [`cache_dir()`](_autosummary/looks.html.md#looks.cache_dir).
* **Return type:**
  [`Materialised`](_autosummary/looks.cache.html.md#looks.cache.Materialised)

### Examples

```pycon
>>> import tempfile
>>> from looks import Ramp
>>> ramp = Ramp.from_hex([(8.2, '#2E0C18'), (100.0, '#FEF0DC')])
>>> with tempfile.TemporaryDirectory() as tmp:
...     first = cube_file(ramp, size=9, into=tmp)
...     again = cube_file(ramp, size=9, into=tmp)
...     (first.hit, again.hit, first.path == again.path)
(False, True, True)
```

It is a path-like, so it goes straight into a filter string:

```pycon
>>> import os
>>> with tempfile.TemporaryDirectory() as tmp:
...     cube = cube_file(ramp, size=9, into=tmp)
...     os.fspath(cube).endswith('.cube')
True
```

### looks.cube_key(spec, `*`, size=33, title='looks_gradient_map')

A content hash of everything that determines the file’s bytes.

A 33-cube is ~950 KB, so a `.cube` is a \*\*build artifact generated into a
cache\*\*, never committed and never carried inside a Look. The ramp is the
spec; this is its address. Two Looks with the same ramp share one file, and
a changed ramp cannot reuse a stale one.

### Examples

```pycon
>>> r = Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')])
>>> a, b = cube_key(r), cube_key(r)
>>> a == b and len(a) == 64
True
>>> cube_key(r, size=17) == cube_key(r, size=33)   # size is identity
False
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cube_text(spec, `*`, size=33, title='looks_gradient_map')

Render an Iridas `.cube` for `spec`, as text.

The lattice order is the format’s own: **red varies fastest**, then green,
then blue. Getting that backwards produces a file that loads without
complaint and swaps the red and blue axes of every colour, which is the
single easiest way to be wrong here.

* **Parameters:**
  * **spec** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp), [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap)]) – A [`Ramp`](_autosummary/looks.html.md#looks.Ramp) (used with default tone) or a [`GradientMap`](_autosummary/looks.html.md#looks.GradientMap).
  * **size** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Lattice edge length. 2 is legal and useful for tests.
  * **title** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Written into the file’s `TITLE` line.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### Examples

```pycon
>>> ramp = Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')])
>>> text = cube_text(ramp, size=2)
>>> print(text.splitlines()[0])
TITLE "looks_gradient_map"
>>> print(text.splitlines()[1])
LUT_3D_SIZE 2
```

Red fastest: entry 1 is (r=1, g=0, b=0), which for a neutral ramp is a
dark grey rather than a bright one, because red carries only 21% of
luminance.

```pycon
>>> first, second = text.splitlines()[5], text.splitlines()[6]
>>> [round(float(x), 3) for x in first.split()]
[0.0, 0.0, 0.0]
>>> round(float(second.split()[0]), 3)
0.532
```

### looks.describe(plan)

A plan as a few lines of text — for a CLI, a log, or a review.

Deliberately not a round-trippable format. Serialisation is
[`looks.spec.plan_to_dict()`](_autosummary/looks.spec.html.md#looks.spec.plan_to_dict)’s job, and a second one would be a second
thing to keep in sync.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.dispersion(stats, `*`, key='sharpness')

The max/min ratio of `key` across `stats` — the quantity to minimise.

A **ratio**, not a variance, for two reasons. Every figure the source
material reports is one (“2.98x -> 1.59x”, “205% retained”, “0.89-1.12x”),
and the statistic is positive and multiplicative, so a variance in raw units
would let one bright clip dominate.

Every pair is checked with [`compare()`](_autosummary/looks.html.md#looks.compare) first.

### Examples

```pycon
>>> base = dict(stage='post_effect', instrument='i', luma_space='coded_y',
...             sample_spec='s', n_frames=5)
>>> before = [ClipStats(source_id=n, sharpness=v, **base)
...           for n, v in [('c01', 72.2), ('c02', 114.3), ('c03', 38.4)]]
>>> round(dispersion(before), 2)          # the shipped V2b spread
2.98
>>> after = [ClipStats(source_id=n, sharpness=v, **base)
...          for n, v in [('c01', 72.2), ('c02', 114.3), ('c03', 71.8)]]
>>> round(dispersion(after), 2)           # V2c, after the per-clip fix
1.59
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.effects()

Every effect `REGISTRY` can serve.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.escape_filter_value(value)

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

### looks.ffmpeg_chain(placement, `*`, backdrop=None)

The resolved `scale,crop,pad` chain for one placement.

**Resolved, not deferred.** ffmpeg can express fit and fill without knowing
the source size, via `scale=W:H:force_original_aspect_ratio=decrease`, and
that form is nearly identical — but *nearly* is the problem: it rounds where
this floors, so 1920x1080 into 1080x1920 differs by one row and the seam
goes black-to-white. More fundamentally, a placement that does not know its
source size cannot be inspected or diffed, which is the premise of the whole
package. Resolve against the clip, then emit.

Only a solid backdrop is emitted here; a [`Blurred`](_autosummary/looks.html.md#looks.Blurred) backdrop needs a
second copy of the input and therefore a two-branch graph, which is the
compiler’s business rather than this function’s.

### Examples

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720))
>>> ffmpeg_chain(p)
'scale=406:720,pad=1280:720:437:0:color=0x000000'
```

Filling crops instead of padding:

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720), mode="fill")
>>> ffmpeg_chain(p)
'scale=1280:2266,crop=1280:720:0:773'
```

A no-op placement emits a no-op chain, not an identity scale:

```pycon
>>> ffmpeg_chain(placement(Size(1280, 720), Size(1280, 720)))
''
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.ffmpeg_terms(env, `*`, realisation='system', today=None)

One probed ffmpeg binary, as [`Terms`](_autosummary/looks.html.md#looks.Terms).

**The environment is an argument.** This takes an [`FfmpegEnv`](_autosummary/looks.html.md#looks.FfmpegEnv) a
caller probed and never probes for itself, because there is not one ffmpeg
on a machine: measured on the machine this package was written on, `PATH`
is 8.1 / GPL-3 / 481 filters while `imageio-ffmpeg`’s bundled binary is
7.1 / GPL-2 / 484, and the filter sets are non-nested. A component that
probes on its own behalf silently binds to whichever binary was first on
`PATH`.

* **Parameters:**
  * **env** ([`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)) – From [`looks.environment.probe()`](_autosummary/looks.environment.html.md#looks.environment.probe).
  * **realisation** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – How this binary was obtained — `"system"` for found on
    `PATH`, `"pypi:<dist>"` for one a distribution ships. It is
    what decides [`Conveyance`](_autosummary/looks.html.md#looks.Conveyance), and therefore rung 3 versus 4.
  * **today** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`date`](https://docs.python.org/3/library/datetime.html#datetime.date)]) – Stamped on the evidence; for tests.
* **Return type:**
  [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms)

### Examples

```pycon
>>> gpl = FfmpegEnv(path='/opt/homebrew/bin/ffmpeg',
...                 version='ffmpeg version 8.1',
...                 licence=Licence.GPL3,
...                 filters=frozenset({'lut3d', 'eq'}))
>>> classify(ffmpeg_terms(gpl)).tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

The same source, built without `--enable-gpl`, is two rungs lower —
which is the whole reason a tier cannot be a constant:

```pycon
>>> lgpl = FfmpegEnv(path='/usr/local/bin/ffmpeg-lgpl',
...                  licence=Licence.LGPL21,
...                  filters=frozenset({'lut3d'}))
>>> classify(ffmpeg_terms(lgpl)).tier
<Tier.WEAK_COPYLEFT: 'weak_copyleft'>
```

A binary nobody probed is unknown, and unknown refuses:

```pycon
>>> classify(ffmpeg_terms(FfmpegEnv())).verdict
<Verdict.UNKNOWN: 'unknown'>
```

### looks.filter_string(name, options=None)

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

### looks.gpl_only_filters()

Filter names FFmpeg gates behind `--enable-gpl`.

### Examples

```pycon
>>> f = gpl_only_filters()
>>> {'eq', 'boxblur', 'cropdetect'} <= f
True
>>> f & {'lut3d', 'curves', 'colorlevels', 'geq'}
frozenset()
```

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.gradient_map(ramp, `*`, accent=None, contrast=1.0, lift=0.0)

Build a [`GradientMap`](_autosummary/looks.html.md#looks.GradientMap), warning about a ramp that reaches black.

The warning is the encoded form of a measured mistake: a ramp whose dark end
sat at L\* 3.6 crushed 16.2% of pixels into the bottom bin, where the
reference it was matching had 0.3%. The reference’s own floor was an
oxblood at L\* 8.22 — it had **no true black at all**.

### Examples

```pycon
>>> import warnings
>>> ok = gradient_map(Ramp.from_hex([(8.2, '#2E0C18'), (100.0, '#FEF0DC')]))
>>> ok.ramp.darkest
8.2
```

```pycon
>>> with warnings.catch_warnings(record=True) as w:
...     warnings.simplefilter('always')
...     _ = gradient_map(Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')]))
...     print(str(w[0].message)[:43])
ramp reaches L* 0.0, below the L* 5.0 floor
```

* **Return type:**
  [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap)

### looks.is_hard_cut(transition, fps, `*`, offset=None)

Will this transition produce no blended frame at all?

Without `offset` this is “might it blend nothing, at some offset” — the
conservative reading, since [`blended_frames()`](_autosummary/looks.html.md#looks.blended_frames) returns the minimum.
With one it is the exact answer for that placement.

```pycon
>>> is_hard_cut(Transition(0.30), 30)
False
>>> is_hard_cut(Transition(0.10), 10)
True
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.is_source_shaped(keyframes)

Is every window geometrically similar to the whole frame?

The condition `zoompan` needs, in the units this module speaks. A window’s
pixel aspect is `(w*iw)/(h*ih)` and the source’s is `iw/ih`, so the two
are similar exactly when the normalised `w` and `h` are equal — which is
why this reads as a suspiciously simple comparison.

```pycon
>>> is_source_shaped([Keyframe(0, Window(0.1, 0.1, 0.5, 0.5))])
True
>>> is_source_shaped([Keyframe(0, Window(0, 0, 1.0, 0.5))])
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.known_filters()

Every filter name FFmpeg n8.1 declares — the universe [`needs_gpl()`](_autosummary/looks.html.md#looks.needs_gpl) checks against.

Extracted from `libavfilter/allfilters.c`, which declares one `extern`
per filter regardless of build flags, so it covers filters the local binary
does not have. That is the right universe: a name absent from *this* build
is still a real filter with a real gate, and refusing it would be a false
alarm, while a name absent from *FFmpeg* is a typo and must raise.

### Examples

```pycon
>>> u = known_filters()
>>> {'eq', 'lut3d', 'vidstabtransform', 'geq'} <= u
True
>>> 'nosuchfilter' in u
False
>>> len(u) > 500
True
```

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.look_from_dict(d)

Rebuild a Look. An unrecognised tag is refused; a missing one is v1.

### Examples

```pycon
>>> look = Look(name="x", steps=(Effect(name="lut3d", params={"a": Ref("r")}),))
>>> back = look_from_dict(look_to_dict(look))
>>> back.steps[0].params["a"]
Ref(key='r', default=<object object at ...>)
>>> look_from_dict({"schema": "looks.look/v9"})
Traceback (most recent call last):
...
looks.spec.SchemaError: this build reads 'looks.look/v1'...
```

* **Return type:**
  [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)

### looks.look_hash(look)

Structural identity of the authored **intent**.

Registry-independent, environment-independent, **policy-independent**.
`metadata` is excluded (labelling, not identity) and so is `policy`: a
ceiling changes what a Look may compile to, never what it asks for.

### Examples

```pycon
>>> from looks.licence import Policy, Tier
>>> a = Look(name="x", steps=(Effect(name="gamma", params={"g": 1.1}),))
>>> look_hash(a) == look_hash(replace(a, name="y"))       # name IS identity
False
>>> look_hash(a) == look_hash(replace(a, metadata={"who": "thor"}))
True
>>> look_hash(a) == look_hash(a.with_policy(Policy(max_tier=Tier.PURE)))
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.look_to_dict(look)

A JSON-able form of a Look, carrying its schema tag.

### Examples

```pycon
>>> d = look_to_dict(Look(name="x", steps=(Effect(name="lut3d"),)))
>>> d["schema"], d["name"]
('looks.look/v1', 'x')
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.materialize(plan, `*`, into=None, name_of=None)

Build every artifact this plan asks for, and return a plan that has them.

`name_of` is how the filter names a cube it was given: by default its
absolute path, so the fragment runs anywhere on this machine. A host that
resolves names itself passes a function of the cube’s path, e.g.
`lambda p: p.relative_to(lut_dir)` for `lut3d=file=<key>.cube`, and
keeps no host path in what it stores (reeleehq/muvid#252). It returns a
string or a path; a path is written with forward slashes on every OS, since
a name is not a Windows path. The name is escaped as the path would have
been. `payload["cube"]` stays the absolute path either way: it is where
the file is, not what to call it, and so a materialised plan’s
`plan_hash` still depends on the folder.

A step’s name is chosen when its cube is built. Giving `name_of` for a
plan already materialised is refused: the request it would rename from is
gone, and ignoring the argument would leave the absolute path in silently.

The split this preserves is the reason it is a separate verb rather than
part of compiling: **\`compile_look\` starts no process and writes no file**,
so a plan is pure data that can be hashed, stored, diffed and sent
somewhere else. Artifacts are what a plan needs to actually *run*, and
acquiring them is a side effect with a directory, a disk and a race in it.

Returns a new plan — the input is left alone, because a caller may well
want to keep the portable one.

Idempotent: a plan with nothing pending is returned unchanged, and running
it twice writes nothing the second time.

### Examples

A plan is built here by hand rather than by [`looks.compile_look()`](_autosummary/looks.html.md#looks.compile_look),
so this example needs no ffmpeg — the point is the verb, and a doctest
that needs a binary is a doctest that does not run in CI.

```pycon
>>> import tempfile
>>> from looks.licence import Tier, terms_for
>>> from looks.spec import ImplRef, LookPlan, Step
>>> impl = ImplRef(effect='gradient_map', backend='ffmpeg',
...                impl='gradient_map.ffmpeg.lut3d',
...                terms=terms_for('ffmpeg')[0])
>>> request = {'stops': [[8.2, '#2E0C18'], [100.0, '#FEF0DC']],
...            'size': 9, 'title': 'demo', 'contrast': 1.0, 'lift': 0.0,
...            'key': 'unused', 'filter_template': 'lut3d=file={file}'}
>>> plan = LookPlan(steps=(Step(effect='gradient_map', impl=impl,
...     tier=Tier.COPYLEFT_TOOL, payload={PENDING: request}),))
>>> len(pending(plan))                      # not built yet
1
>>> with tempfile.TemporaryDirectory() as tmp:
...     ready = materialize(plan, into=tmp)
...     pending(ready) == ()
True
>>> ready.steps[0].payload['filter'].startswith('lut3d=file=')
True
```

A host that names cubes relative to its own folder:

```pycon
>>> with tempfile.TemporaryDirectory() as tmp:
...     named = materialize(plan, into=tmp, name_of=lambda p: p.name)
...     named.steps[0].payload['filter'] == f"lut3d=file={Path(named.steps[0].payload['cube']).name}"
True
```

### looks.measure(source, `*`, source_id='', vf='', frames=5, fps=1.0, ffmpeg_version='unknown', ffprobe='ffprobe', timeout=120.0)

Measure one clip, at the source or through a Look’s compiled chain.

Supplying `vf` makes this a `post_effect` measurement, which is the one
that governs a resolver’s answer.

`ffmpeg_version` enters [`ClipStats.instrument`](_autosummary/looks.html.md#looks.ClipStats.instrument), so pass the version
from a [`looks.environment.FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv) rather than letting it default —
the filters’ outputs are version-dependent, and `unknown` is honest but
makes every measurement incomparable with a properly-labelled one, which is
the intended pressure.

* **Raises:**
  [**MeasurementError**](_autosummary/looks.html.md#looks.MeasurementError) – The probe could not run.
* **Return type:**
  [`ClipStats`](_autosummary/looks.html.md#looks.ClipStats)

### looks.needs_gpl(filters, `*`, known=None)

Which of `filters` exist only in a GPL build, in the order given.

The point of the package in one function: a chain that reaches for the
obvious grade filter is not portable to an LGPL build, and nothing in the
ffmpeg CLI will tell you, because the binary you are holding runs it fine.

**Every name is validated first, and an unrecognised one raises.** This
function is an allowlist-by-absence — a name carrying no gate is reported
GPL-free — so without the check a typo, a wrong case, or a filter from a
newer ffmpeg is a *computed false permission*. That is not a hypothetical:
before the check, `needs_gpl(['nosuchfilter'])` and `needs_gpl(['EQ'])`
both returned `()`.

* **Parameters:**
  * **filters** ([`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Filter names, in the order they appear in a chain.
  * **known** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]) – The universe to validate against. Pass
    [`FfmpegEnv.filters`](_autosummary/looks.html.md#looks.FfmpegEnv.filters) to also catch a name this build does not
    have; the default is [`known_filters()`](_autosummary/looks.html.md#looks.known_filters), every filter FFmpeg
    n8.1 declares.
* **Raises:**
  [**UnknownFilter**](_autosummary/looks.html.md#looks.UnknownFilter) – A name is not in `known`.
* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### Examples

```pycon
>>> needs_gpl(['scale', 'eq', 'lut3d', 'boxblur'])
('eq', 'boxblur')
>>> needs_gpl(['curves', 'colorlevels', 'lut3d'])
()
```

A name that is not a filter raises rather than reporting GPL-free:

```pycon
>>> needs_gpl(['nosuchfilter'])
Traceback (most recent call last):
...
looks.environment.UnknownFilter: not known ffmpeg filters: ['nosuchfilter']...
```

Case matters, because it matters to ffmpeg:

```pycon
>>> needs_gpl(['EQ'])
Traceback (most recent call last):
...
looks.environment.UnknownFilter: not known ffmpeg filters: ['EQ']...
```

### looks.output_key(plan, source_digest)

The content-addressed key of what this plan makes from these bytes.

`source_digest` is a digest of the source’s **content**, never its path or
its URL. That signature is `falaw`’s D1 defect stated as a type: keying on
upstream *URLs* made a byte-identical regeneration miss the cache.

`looks` computes the formula and **refuses to open the file**, because
reading bytes is execution.

### Examples

```pycon
>>> k = output_key(LookPlan(), "a" * 64)
>>> len(k)
64
>>> k == output_key(LookPlan(), "b" * 64)
False
>>> output_key(LookPlan(), "/path/to/clip.mp4")
Traceback (most recent call last):
...
looks.spec.SpecError: source_digest must be a content digest...
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.payloads(plan, backend=None)

Every step’s payload, optionally for one backend.

The reading surface for a stored plan: an `ffmpeg` payload is fully
inspectable, so this is how a caller sees the exact filtergraph a plan
stands for without running anything.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.pending(plan)

The cube addresses this plan needs and has not been given.

Empty means the plan is ready to run. This is the question a caller should
ask before handing a plan to a backend, and it is what
[`looks.ffmpeg.vf()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.vf) answers with a refusal rather than a guess.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.pipe_plan(plan, `*`, source, clip=None, pix_fmt='bgr24')

Arrange a compiled plan as processes — emitted as data, never started.

* **Parameters:**
  * **source** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – What the first decoder reads. Passed through verbatim; `looks`
    does not open it.
  * **clip** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ClipSpec`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec)]) – The clip the plan was compiled against. Defaults to the plan’s own.
* **Raises:**
  [**PipeError**](_autosummary/looks.html.md#looks.PipeError) – If the plan needs a raw-frame boundary and cannot be arranged
      safely across it — an undeclared time origin under a gated step, or
      a gate baked into a filter string.
* **Return type:**
  [`PipePlan`](_autosummary/looks.pipe.html.md#looks.pipe.PipePlan)

### Examples

A plan of pure ffmpeg steps is one segment and costs no boundary. The
plan is built here by hand rather than compiled, so the example needs no
ffmpeg — a doctest that needs a binary is a doctest CI does not run.

```pycon
>>> from looks.licence import Tier, terms_for
>>> from looks.spec import ImplRef, LookPlan, Step
>>> impl = ImplRef(effect='blur', impl='blur.ffmpeg.gblur',
...                backend='ffmpeg', terms=terms_for('ffmpeg')[0])
>>> plan = LookPlan(steps=(Step(effect='blur', impl=impl,
...     tier=Tier.COPYLEFT_TOOL, payload={'filter': 'gblur=sigma=2'}),))
>>> arranged = pipe_plan(plan, source='in.mp4')
>>> len(arranged), arranged.boundaries
(1, 0)
```

### looks.placement(source, target, `*`, mode='fit', rounding='exact_floor')

The full geometric answer for one clip.

`fit` pads and never crops; `fill` crops and never pads; `stretch`
does neither.

### Examples

A portrait source into a landscape frame, fitted — padded left/right:

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720))
>>> p.scale, p.crop, p.offset
(Size(width=406, height=720), None, (437, 0))
```

The same pair, filled — cropped top/bottom, nothing padded:

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720), mode="fill")
>>> p.scale, p.crop, p.offset
(Size(width=1280, height=2266), Box(x=0, y=773, width=1280, height=720), None)
```

Same size in and out: nothing happens at all.

```pycon
>>> p = placement(Size(1280, 720), Size(1280, 720))
>>> p.scale, p.crop, p.offset, p.resamples
(Size(width=1280, height=720), None, None, False)
```

* **Return type:**
  [`Placement`](_autosummary/looks.geometry.html.md#looks.geometry.Placement)

### looks.plan_from_dict(d, `*`, impls)

Rebuild a plan, given the implementations its steps name.

**\`\`impls\`\` is required, and a step naming one that is absent raises.** A
serialised step carries its implementation’s *key*, not its
[`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms) — and reconstructing an `ImplRef` from a key
alone would mean inventing the terms, which is inventing a licence verdict.
In a package whose thesis is that unknown refuses, a plan that rehydrates
into a confident tier nobody observed is the worst possible artifact.

So the caller supplies the registry it trusts, and a plan built against
implementations this process does not have is a refusal rather than a guess.
That is also what makes a stored plan safe to receive from elsewhere: it
cannot name its way into a capability the receiving process did not already
install.

* **Raises:**
  [**SchemaError**](_autosummary/looks.html.md#looks.SchemaError) – An unrecognised schema tag, or a step naming an
      implementation `impls` does not carry.
* **Return type:**
  [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan)

### Examples

```pycon
>>> from looks.licence import terms_for, Tier
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0])
>>> plan = LookPlan(steps=(Step(effect="lut3d", impl=impl,
...                             tier=Tier.WEAK_COPYLEFT,
...                             payload={"filter": "lut3d=x.cube"}),))
>>> back = plan_from_dict(plan_to_dict(plan), impls={impl.impl: impl})
>>> plan_hash(back) == plan_hash(plan)
True
```

A plan naming an implementation this process lacks is refused, not
approximated:

```pycon
>>> plan_from_dict(plan_to_dict(plan), impls={})
Traceback (most recent call last):
...
looks.spec.SchemaError: this plan names implementations this process
does not have: ['lut3d.ffmpeg.default']...
```

### looks.plan_hash(plan)

Identity of the compiled pipeline — *will this produce the same pixels?*

Folds, per step: the implementation key **and its version**, the resolved
parameters, the span and the compiled payload; plus the clip’s geometry
**and its colour state**, and the environment fingerprint.

`impl_version` folds in **unconditionally**. `nw` and `falaw` omit
theirs when it equals its default; that is a *migration device* protecting
an installed base of cache keys, and `looks` has no installed base. Do not
copy the sentinel.

### Examples

```pycon
>>> plan_hash(LookPlan()) == plan_hash(LookPlan())
True
>>> a = LookPlan(clip=ClipSpec(width=2, height=2, fps=1.0))
>>> b = LookPlan(clip=ClipSpec(width=2, height=2, fps=1.0,
...                            color_range="full"))
>>> plan_hash(a) == plan_hash(b)      # colour state is identity
False
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.plan_to_dict(plan)

A JSON-able form of a plan, carrying its schema tag.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.probe(ffmpeg='ffmpeg', `*`, timeout=20.0)

Interrogate one ffmpeg binary. Three subprocess calls, no input, no output.

Returns a [`FfmpegEnv`](_autosummary/looks.html.md#looks.FfmpegEnv) in every case, including when `ffmpeg` is not
installed — the absence of a binary is a fact about the machine, and a
caller diagnosing it needs a value rather than an exception.

* **Parameters:**
  * **ffmpeg** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Binary name (looked up on `PATH`) or an explicit path.
  * **timeout** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Seconds allowed per probe call.
* **Return type:**
  [`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)

### Examples

```pycon
>>> env = probe('a-binary-that-does-not-exist')
>>> env.available
False
>>> env.licence
<Licence.UNKNOWN: 'unknown'>
>>> env.notes[0]
"no 'a-binary-that-does-not-exist' on PATH"
```

### looks.probes_for(spread, parameter)

A [`Spread`](_autosummary/looks.html.md#looks.Spread) as the probes [`looks.resolve_across()`](_autosummary/looks.html.md#looks.resolve_across) takes.

The join between the two halves of RULE N: this module answers the
set-relative question, and `resolve_across` applies the answer, turning
each `SET_RELATIVE` Look into an `EXTERNAL` one that will not be asked
again against a different set.

* **Parameters:**
  **parameter** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) key the value fills in.
* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### Examples

```pycon
>>> spread = Spread(choices=(Choice('c01', 0.75, 40.0),
...                          Choice('c02', 0.5, 42.0)),
...                 ratio=1.05, log_spread=0.049,
...                 dispersion='full_range', statistic='sharpness')
>>> probes_for(spread, 'scale')
({'scale': 0.75}, {'scale': 0.5})
```

### looks.reframe(source, target, `*`, mode='fit', backdrop=None, rounding='exact_floor')

[`placement()`](_autosummary/looks.html.md#looks.placement) plus a backdrop.

* **Return type:**
  [`Reframe`](_autosummary/looks.geometry.html.md#looks.geometry.Reframe)

### looks.reframe_motion(keyframes, `*`, aspect_tolerance=1e-06)

Split a path into a static reframing crop and a path relative to it.

`zoompan`’s `zoom` is one scalar, so it can only ever show a window
similar to its input. A Ken Burns path over a 4:3 still delivered at 16:9 is
therefore not directly compilable — and that is the headline case, not an
edge one.

The fix is derived geometry, which is why it lives here rather than with
whoever authored the path: nobody *chooses* the reframe, it falls out of the
mismatch between the source’s shape and the delivery’s. Crop the source once
to the windows’ own aspect, then move within that — and the windows, being
that aspect, are similar to it.

The crop is the **bounding box of every window**, grown on one axis to reach
the required aspect and nudged to stay inside the frame. Bounding box rather
than a centred crop because a centred one can exclude a window the path
actually visits, which would silently reframe the shot.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Window`](_autosummary/looks.motion.html.md#looks.motion.Window)], [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Keyframe`](_autosummary/looks.motion.html.md#looks.motion.Keyframe), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]]
* **Returns:**
  `(None, keyframes)` when no reframe is needed — so a path that already
  worked compiles to the identical fragment it did before. Otherwise the
  crop and the path re-expressed against it.

A path already shaped like its source needs nothing:

```pycon
>>> reframe([Keyframe(0, Window(0.25, 0.25, 0.5, 0.5))])[0] is None
True
```

A 16:9-shaped window over a square-normalised frame is reframed, and the
re-expressed window comes out square — which is what `zoompan` requires:

```pycon
>>> crop, path = reframe([Keyframe(0, Window(0.0, 0.25, 1.0, 0.5))])
>>> crop
Window(x=0.0, y=0.25, w=1.0, h=0.5)
>>> path[0].window
Window(x=0.0, y=0.0, w=1.0, h=1.0)
```

* **Raises:**
  [**MotionError**](_autosummary/looks.html.md#looks.MotionError) – If the windows are not all the same shape (an anisotropic
      zoom, which `zoompan` cannot express at all), or if the source
      cannot supply a frame of the needed aspect containing the whole path.
* **Return type:**
  [*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[*Window*](_autosummary/looks.motion.html.md#looks.motion.Window) | *None*, [*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[*Keyframe*](_autosummary/looks.motion.html.md#looks.motion.Keyframe), …]]

### looks.register_defaults(registry=None)

Register the built-in ffmpeg effects. Idempotent per registry.

Called once on `import looks`. Pass your own registry to get an
independent set — the module-level default is the one
[`looks.compile.compile_look()`](_autosummary/looks.compile.html.md#looks.compile.compile_look) uses.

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
  [`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)

### looks.register_effect(impl, compiler, \*\*kwargs)

Register into `REGISTRY`. See [`EffectRegistry.register()`](_autosummary/looks.html.md#looks.EffectRegistry.register).

* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

### looks.resolve(look, probe={})

Replace every [`Ref`](_autosummary/looks.html.md#looks.Ref) from one clip’s `probe`.

The **identity** on a Look holding no Refs, so a caller who already has
numbers never meets this function.

* **Raises:**
  * [**SpecError**](_autosummary/looks.html.md#looks.SpecError) – The Look is `SET_RELATIVE` — RULE N. Its target is the
        set’s own distribution, which one clip cannot supply.
  * [**UnresolvedParameter**](_autosummary/looks.html.md#looks.UnresolvedParameter) – A Ref with no default that `probe` does not
        answer.
* **Return type:**
  [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)

### Examples

```pycon
>>> look = Look(steps=(Effect(name="flatten", params={"scale": Ref("s")}),))
>>> resolve(look, {"s": 0.75})[0].params["scale"]
0.75
>>> resolve(Look(steps=(Effect(name="lut3d"),)))     # identity
Look(steps=(Effect(name='lut3d', ...),), ...)
```

A set-relative Look refuses the single-clip resolver:

```pycon
>>> resolve(Look(target=Target.SET_RELATIVE), {})
Traceback (most recent call last):
...
looks.spec.SpecError: this Look is SET_RELATIVE...
```

### looks.resolve_across(look, probes)

One resolved Look per probe — N in, N out.

The resolver for a target that is the set’s own distribution. This function
does **not** compute the cross-clip answer: it applies per-clip probes a
caller has already solved for, because choosing them requires running the
effect, and running things is not this package’s job. See
[`looks.measure`](_autosummary/looks.html.md#looks.measure) for the measurement half.

### Examples

```pycon
>>> look = Look(target=Target.SET_RELATIVE,
...             steps=(Effect(name="flatten", params={"scale": Ref("s")}),))
>>> got = resolve_across(look, [{"s": 0.5}, {"s": 0.5}, {"s": 0.75}])
>>> [lk[0].params["scale"] for lk in got]
[0.5, 0.5, 0.75]
```

Each result is EXTERNAL: the set-relative question has been answered,
and re-resolving would ask it again against a different set.

```pycon
>>> got[0].target
<Target.EXTERNAL: 'external'>
>>> resolve_across(look, [])
Traceback (most recent call last):
...
looks.spec.SpecError: resolve_across needs at least one probe...
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Look`](_autosummary/looks.spec.html.md#looks.spec.Look), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.runs(plan)

Maximal runs of consecutive steps sharing a backend.

The first thing the fold needs, and worth its own name because “how many
processes does this plan cost” is answered from it.

```pycon
>>> from looks.spec import LookPlan
>>> runs(LookPlan())
()
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Step`](_autosummary/looks.spec.html.md#looks.spec.Step), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]], [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.scaled_size(source, target, `*`, mode='fit', rounding='exact_floor')

The size the source is scaled to, before any crop or pad.

### Examples

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="fit")
Size(width=1080, height=607)
```

The rounding rule is visible right here, on an ordinary input — this is
the 607-versus-608 disagreement, not a contrived case:

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="fit",
...             rounding="exact_half_away")
Size(width=1080, height=608)
```

`fill` covers instead of fitting, so it goes the other way:

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="fill")
Size(width=3413, height=1920)
```

`stretch` is the target, by definition:

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="stretch")
Size(width=1080, height=1920)
```

* **Return type:**
  [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)

### looks.select_impl(effect, candidates, \*, policy=Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)), available_filters=None)

Choose an implementation for `effect`, or raise saying why not.

In order: honour an explicit `impl` or `backend` pin, drop anything the
environment cannot run, drop anything the policy refuses, drop anything that
cannot be gated when the effect has a span, then take the lowest tier and
break ties on [`ImplRef.preference`](_autosummary/looks.html.md#looks.ImplRef.preference).

**A pin narrows, it never permits.** A pinned implementation the policy
refuses is still refused — otherwise the pin is a way to assert a tier,
which is the thing [`Effect`](_autosummary/looks.html.md#looks.Effect) deliberately cannot do.

* **Raises:**
  * [**SpecError**](_autosummary/looks.html.md#looks.SpecError) – Nothing survived, with the reason.
  * [**SpanUnsupported**](_autosummary/looks.html.md#looks.SpanUnsupported) – Every survivor refuses a span the effect carries.
* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

### Examples

```pycon
>>> from looks.licence import terms_for, Policy, Tier
>>> ff = terms_for("ffmpeg")[0]
>>> cands = [ImplRef(effect="blur", impl="blur.ffmpeg.gblur",
...                  backend="ffmpeg", terms=ff, requires_filters=("gblur",))]
>>> select_impl(Effect(name="blur"), cands).impl
'blur.ffmpeg.gblur'
```

A filter this build lacks removes the candidate:

```pycon
>>> select_impl(Effect(name="blur"), cands,
...             available_filters=frozenset({"scale"}))
Traceback (most recent call last):
...
looks.spec.SpecError: no implementation of 'blur' survived...
```

### looks.snap_even(size)

Both axes rounded **down** to even — the yuv420p requirement.

H.264 in yuv420p subsamples chroma 2x2, so an odd dimension is not
encodable. Down rather than up, so the result never exceeds a target the
caller asked for.

### Examples

```pycon
>>> snap_even(Size(1439, 1081))
Size(width=1438, height=1080)
>>> snap_even(Size(1920, 1080))
Size(width=1920, height=1080)
```

* **Return type:**
  [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)

### looks.social_size(name)

Resolve a `SOCIAL_SIZES` preset name.

A convenience over [`Size`](_autosummary/looks.html.md#looks.Size), never a parallel vocabulary — nothing else
in this module accepts a preset name, so a preset cannot acquire behaviour
of its own.

### Examples

```pycon
>>> social_size('shorts')
Size(width=1080, height=1920)
>>> social_size('myspace')
Traceback (most recent call last):
...
looks.geometry.GeometryError: unknown size preset 'myspace'; known: ...
```

* **Return type:**
  [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)

### looks.solve_across(candidates, `*`, statistic='sharpness', objective='min_spread', dispersion='full_range', drop=0)

One parameter value per clip, so the set’s measurements sit close together.

* **Parameters:**
  * **candidates** ([`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`Candidate`](_autosummary/looks.across.html.md#looks.across.Candidate)]]) – `{source_id: [Candidate, ...]}` — the grid, already
    measured. This module does not measure; see [`looks.measure`](_autosummary/looks.html.md#looks.measure).
  * **statistic** ([`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'sharpness'`, `'blur'`]) – Which measurement to make consistent.
  * **objective** ([`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'min_spread'`]) – `"min_spread"`, and only that. See `Objective`.
  * **dispersion** ([`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'full_range'`, `'trimmed_range'`]) – `"full_range"` (max/min over every clip) or
    `"trimmed_range"` (allow `drop` clips outside the window).
  * **drop** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – How many clips may sit outside. Only with `trimmed_range`.
* **Raises:**
  [**AcrossError**](_autosummary/looks.html.md#looks.AcrossError) – If the inputs cannot yield an answer — no clips, a clip
      with an empty grid, measurements that are not comparable with each
      other, a missing or non-positive statistic, or a `drop` that would
      leave nothing to be consistent about.
* **Return type:**
  [`Spread`](_autosummary/looks.across.html.md#looks.across.Spread)

### Examples

Three clips, each with two candidates. The solver picks the combination
whose measurements sit closest together, not the sharpest one each:

```pycon
>>> def stats(source_id, sharpness):
...     return ClipStats(source_id=source_id, stage='post_effect',
...                      instrument='x', luma_space='coded_y',
...                      sample_spec='uniform:5', n_frames=5,
...                      sharpness=sharpness)
>>> got = solve_across({
...     'c01': [Candidate(0.5, stats('c01', 100.0)),
...             Candidate(0.75, stats('c01', 40.0))],
...     'c02': [Candidate(0.5, stats('c02', 42.0)),
...             Candidate(0.75, stats('c02', 20.0))],
...     'c03': [Candidate(0.5, stats('c03', 38.0)),
...             Candidate(0.75, stats('c03', 12.0))],
... })
>>> [(c.source_id, c.value) for c in got.choices]
[('c01', 0.75), ('c02', 0.5), ('c03', 0.5)]
>>> round(got.ratio, 3)
1.105
```

Choosing the sharpest everywhere would have been far worse:

```pycon
>>> round(100.0 / 38.0, 3)
2.632
```

### looks.sweep(into=None, `*`, keep=None)

Delete cached cubes, optionally keeping a set of keys. Returns what went.

There is no eviction policy and this is not one — it is the caller’s own
decision, made explicit. Every entry is reproducible from its key, so
deleting all of them is always safe; the only cost is regenerating, at
0.141 s per 33-cube.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.terms_for(provider, realisation=None, component=None)

Every ledger row matching a provider, optionally narrowed.

Returns **all** matching components, because a provider is assessed by its
worst one and handing back a single row would be the per-package key the
ledger deliberately does not have.

### Examples

```pycon
>>> [t.component for t in terms_for('moviepy')]
['code', 'transitive']
>>> assess(terms_for('moviepy')).tier
<Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>
>>> terms_for('no-such-provider')
()
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.unmet_filters(plan, env)

Filters this plan needs that this binary does not have.

Separate from [`audit()`](_autosummary/looks.html.md#looks.audit) on purpose: a licence refusal is about what a
caller may do, and a missing filter is about what a machine can do. They
fail for different reasons, are fixed by different people, and collapsing
them produces a message that helps neither.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.unverified_claims()

What the research explicitly did **not** establish.

Recorded rather than omitted: an unverified claim asserted as fact defeats
the point of the whole design, and the claims here are the ones somebody
will otherwise assume were checked.

### Examples

```pycon
>>> len(unverified_claims()) >= 4
True
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.vf(plan, `*`, gate=True)

A whole plan as one `-vf` fragment: input-index-free, splice-ready.

The seam every consumer asked for is one string — `muvid` splices it into
the filter chain `_render_part` already builds, and that only works if
nothing here names a stream.

Every YUV<->RGB conversion the chain needs is declared in the clip’s matrix
(`matrix_wrap()`): around RGB-only steps on any clip, and around
YUV-only ones on an RGB clip (issue #56). An RGB clip that declares no
YUV matrix (`gbr` is the honest tag for one) is not refused for a YUV-only
step, unlike rule 22: ffmpeg then makes both conversions with one guess,
and an identity round trip measured 1/255.

* **Raises:**
  [**FfmpegBackendError**](_autosummary/looks.html.md#looks.FfmpegBackendError) – If a step’s filter fragment is not lexically closed
      (an open quote or a dangling backslash), if a step is not ffmpeg-backed, or is gated to a
      span its filter cannot honour. The second is why
      [`timeline`](_autosummary/looks.spec.html.md#looks.spec.ImplRef.timeline) exists: `zoompan` and
      `elbg` carry no timeline support, so an `at` on them would be
      accepted by the string and ignored by the binary.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.write_cube(spec, path, `*`, size=33, title='looks_gradient_map')

Write the `.cube` for `spec` to `path` and return it.

Creates parent directories. Writing is not conditional on the file’s
absence — the caller owns the cache policy, and this owns the bytes.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### looks.xfade_options(transition, `*`, offset, fps=None, first_clip_s=None)

The `xfade` options for this transition — options, not a filter.

`xfade` takes two video inputs, and a compiled fragment in this package
references no input index (rule 20). So the host wires the two streams and
splices these options in; `looks` says what the transition IS.

* **Parameters:**
  * **offset** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – When the transition starts, in the output’s timeline. The host’s
    number, because it depends on how the host laid out its cuts.
  * **fps** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]) – When given, the transition is checked against it — a transition
    that blends nothing is refused rather than emitted.
  * **first_clip_s** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]) – The duration of the stream the transition starts in. When
    given, an offset the clip cannot reach is refused. ffmpeg does NOT
    refuse it: measured on two 1.0 s clips, `offset=1.5` exits 0 and
    blends nothing — a fade in the record and a cut on screen, which is
    the same failure a zero duration is refused for.
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### Examples

```pycon
>>> xfade_options(Transition(0.5, 'circleopen'), offset=2.0)
{'transition': 'circleopen', 'duration': 0.5, 'offset': 2.0}
```

```pycon
>>> xfade_options(Transition(0.02), offset=1.0, fps=25)
Traceback (most recent call last):
...
looks.transition.TransitionError: a 0.02 s transition at 25 fps blends 0
frames...
```

### looks.zoompan_fragment(keyframes, `*`, output, fps, aspect_tolerance=1e-06)

A path whose window size varies, compiled to `zoompan`.

* **Parameters:**
  * **output** ([`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)) – The delivery size. `zoompan` must be told one — it resamples
    the window to a fixed output rather than emitting the window’s own
    pixels.
  * **fps** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – **The source’s frame rate**, required rather than defaulted.
    `zoompan`’s own default is 25, and passing the wrong one preserves
    the frame *count* while restamping it: 20 frames at 10 fps became 20
    frames at 25 fps, i.e. a 2.0 s clip silently became 0.8 s. A frame
    count check — the obvious check — passes in both cases.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

```pycon
>>> zoompan_fragment(
...     [Keyframe(0, Window.full()), Keyframe(2, Window(0.25, 0.25, 0.5, 0.5))],
...     output=Size(1920, 1080), fps=30,
... )
"zoompan=d=1:s=1920x1080:fps=30:z='1/(1+(-0.5)*min(max((in_time-0)/2,0),1))':x='iw*(0+(0.25)*min(max((in_time-0)/2,0),1))':y='ih*(0+(0.25)*min(max((in_time-0)/2,0),1))'"
```

* **Raises:**
  [**MotionError**](_autosummary/looks.html.md#looks.MotionError) – If any window is not geometrically similar to the source
      frame. `zoom` is a single scalar, so the visible region is always
      `(iw/zoom, ih/zoom)` — one axis cannot be zoomed differently from
      the other, and honouring one while distorting the other silently is
      the failure this refuses.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

### Modules

| [`across`](_autosummary/looks.across.html.md#module-looks.across)                     | Choosing one parameter per clip so a SET looks consistent — exactly, not by search.   |
|-------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------|
| [`cache`](_autosummary/looks.cache.html.md#module-looks.cache)                       | A `.cube` is a build artifact.                                                        |
| [`cli`](_autosummary/looks.cli.html.md#module-looks.cli)                           | The command line: thin adapters over the library, and no logic of its own.            |
| [`compile`](_autosummary/looks.compile.html.md#module-looks.compile)                   | A Look plus a clip plus a binary, compiled into a plan — and re-checked.              |
| [`environment`](_autosummary/looks.environment.html.md#module-looks.environment)           | What the ffmpeg on *this* machine actually is, and what it can actually do.           |
| [`fflex`](_autosummary/looks.fflex.html.md#module-looks.fflex)                       | ffmpeg's filtergraph text, read the way ffmpeg reads it: the parse beside the escape. |
| [`ffmpeg`](_autosummary/looks.ffmpeg.html.md#module-looks.ffmpeg)                     | The ffmpeg backend: filter strings, escaping, and the first effects.                  |
| [`frame_dependency`](_autosummary/looks.frame_dependency.html.md#module-looks.frame_dependency) | Can this effect flicker? Answered by measurement, not by judgement.                   |
| [`geometry`](_autosummary/looks.geometry.html.md#module-looks.geometry)                 | Where a source frame lands inside a target frame.                                     |
| [`licence`](_autosummary/looks.licence.html.md#module-looks.licence)                   | What an implementation costs you in obligations, and when to refuse it.               |
| [`lut`](_autosummary/looks.lut.html.md#module-looks.lut)                           | Gradient-map 3D LUTs: a colour ramp in, an Iridas `.cube` out.                        |
| [`motion`](_autosummary/looks.motion.html.md#module-looks.motion)                     | A camera path, compiled to an ffmpeg fragment — the compile half of RULE G.           |
| [`params`](_autosummary/looks.params.html.md#module-looks.params)                     | One parameter schema per effect: names, types, defaults and bounds, once.             |
| [`pipe`](_autosummary/looks.pipe.html.md#module-looks.pipe)                         | A plan that mixes backends, as a pipe — emitted as data, never spawned.               |
| [`region`](_autosummary/looks.region.html.md#module-looks.region)                     | A tracked region, compiled to a per-frame condition: the data half of `region`.       |
| [`registry`](_autosummary/looks.registry.html.md#module-looks.registry)                 | Which implementations exist, and how to reach the code behind a plan.                 |
| [`spec`](_autosummary/looks.spec.html.md#module-looks.spec)                         | What a stylization *is*, before anything runs.                                        |
| [`stages`](_autosummary/looks.stages.html.md#module-looks.stages)                     | The canonical stage order, and a check that warns when a Look departs from it.        |
| [`transition`](_autosummary/looks.transition.html.md#module-looks.transition)             | How one shot gives way to the next — the vocabulary, not the graph.                   |


# _autosummary/looks.across.html.md

# looks.across

Choosing one parameter per clip so a SET looks consistent — exactly, not by search.

The measured rule this mechanises: a single global flattening scale made the
softest of three sources softer still, so it became the softest thing on screen.
Per-clip choice beat it — \*\*2.004x against uniform’s 2.213x and
sharpest-everywhere’s 2.364x\*\* — where the number is the ratio between the
brightest and dimmest post-effect measurement across the set. Lower is more
consistent.

So the question is: given a grid of candidate parameter values per clip, and a
measurement of what each candidate produces, which value does each clip get?

### It is closed-form, and the closed form matters

Reaching for the exhaustive product is the natural move and it is hopeless:

```
|G|^|S|
```

 is **8³⁰ ≈ 1.24 x 10²⁷** at the documented size. But the problem is the
classic *narrowest window containing one element from each of N sorted lists*,
which a single sorted sweep with two pointers answers exactly. Measured here:
**0.093 ms at N=30, |G|=8**, and 4000 randomised trials against brute force with
ties, duplicates and repeated values across lists — **zero disagreements**.

### Why logs

Minimising the spread of `log(x)` *is* minimising the ratio `max/min` — the
same objective, the same chosen values, verified. Logs are what turn a ratio
into a difference, which is what a sweep can add up. The consequence worth
having is that the objective is **scale-independent**: multiply every
measurement by a thousand and the answer does not move.

The consequence worth refusing is that `log(0)` does not exist, and a
Laplacian variance genuinely can be 0 on a flat clip. So a non-positive
measurement is a refusal. Clamping it to a small epsilon would be inventing a
measurement, which is the one thing this package will not do.

### Why the dispersion functional is a separate field

`max/min` is defensible at N=3 and fragile at N=30, because one clip that
cannot be fixed sets the whole window. Measured, with 29 clips that can all land
near one value and a thirtieth whose entire grid sits ten times away:

| functional             | ratio      |
|------------------------|------------|
| every clip (max/min)   | **9.026x** |
| dropping the worst one | **1.037x** |

The outlier accounts for **98.3%** of the log window, and the other 29 clips’
whole remaining freedom moves the objective by about 13%. Their choices have
stopped mattering.

And the trim costs no exactness — that is the point. “Narrowest window covering
at least N-k of the lists” is the same sweep with a `>=` in place of an `==`,
and it agreed with brute force over 1500 trials. So the functional is a field
rather than a fork.

### What this module does not do

It does not measure. [`looks.measure`](_autosummary/looks.html.md#looks.measure) does that, by running ffmpeg, and
[`looks.resolve_across()`](_autosummary/looks.html.md#looks.resolve_across) applies the answer. This is the arithmetic in
between: measurements in, one value per clip out.

### Module Attributes

| [`Objective`](_autosummary/looks.across.html.md#looks.across.Objective)   | there is no honest reason to *maximise* the spread of a set's appearance, and a one-member Literal makes asking for it unrepresentable rather than merely unwise.   |
|--------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`Statistic`](_autosummary/looks.across.html.md#looks.across.Statistic)   | Which measurement to make consistent.                                                                                                                               |
| [`Dispersion`](_autosummary/looks.across.html.md#looks.across.Dispersion)  | How the spread of the chosen values is summarised.                                                                                                                  |

### Functions

| [`probes_for`](_autosummary/looks.across.html.md#looks.across.probes_for)(spread, parameter)                  | A [`Spread`](_autosummary/looks.across.html.md#looks.across.Spread) as the probes [`looks.resolve_across()`](_autosummary/looks.html.md#looks.resolve_across) takes.   |
|-------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`solve_across`](_autosummary/looks.across.html.md#looks.across.solve_across)(candidates, \*[, statistic, ...]) | One parameter value per clip, so the set's measurements sit close together.                                                                                                   |

### Classes

| [`Candidate`](_autosummary/looks.across.html.md#looks.across.Candidate)(value, stats)                        | One candidate parameter value, and what it measured.                 |
|-------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`Choice`](_autosummary/looks.across.html.md#looks.across.Choice)(source_id, value, statistic)            | The value one clip was given, and the measurement that justifies it. |
| [`Spread`](_autosummary/looks.across.html.md#looks.across.Spread)(choices, ratio, log_spread, ...[, ...]) | The answer: one choice per clip, and how consistent the set now is.  |

### Exceptions

| [`AcrossError`](_autosummary/looks.across.html.md#looks.across.AcrossError)   | A set-relative question that cannot be answered as asked.   |
|----------------------------------------------------------------|-------------------------------------------------------------|

### *exception* looks.across.AcrossError

Bases: [`MeasurementError`](_autosummary/looks.html.md#looks.MeasurementError)

A set-relative question that cannot be answered as asked.

### *class* looks.across.Candidate(value, stats)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One candidate parameter value, and what it measured.

`value` is whatever the parameter is — a flattening scale, a sigma, a
level count. It is carried opaquely: this module compares *measurements*,
never parameters.

### *class* looks.across.Choice(source_id, value, statistic)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The value one clip was given, and the measurement that justifies it.

### looks.across.Dispersion

How the spread of the chosen values is summarised.

`full_range` is `max/min` over every clip. `trimmed_range` allows
`drop` clips to sit outside the window, which is what keeps one unfixable
clip from setting the objective for the other twenty-nine. Both are solved
exactly by the same sweep.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘full_range’, ‘trimmed_range’]

### looks.across.Objective

there is no honest
reason to *maximise* the spread of a set’s appearance, and a one-member
Literal makes asking for it unrepresentable rather than merely unwise.

* **Type:**
  The objective. **Exactly one member, deliberately**

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘min_spread’]

### *class* looks.across.Spread(choices, ratio, log_spread, dispersion, statistic, outside=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The answer: one choice per clip, and how consistent the set now is.

`ratio` is the headline — the same number the measured rule is quoted in,
so a caller can compare it against uniform’s 2.213x directly. It is
`exp(log_spread)` and the two are reported together because the first is
what a person reads and the second is what the solver minimised.

#### outside *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]* *= ()*

Clips the trim left outside the window. Empty under `full_range`.
Named rather than counted, because *which* clip could not be fixed is
the interesting half of the answer.

#### to_dict()

The spread as a JSON-serialisable dict (`looks.spread/v1`).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.across.Statistic

Which measurement to make consistent. Closed, because the objective is a
RATIO and only a positive-valued statistic has one — an offset-valued field
would give a ratio that changes when the offset does.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘sharpness’, ‘blur’]

### looks.across.probes_for(spread, parameter)

A [`Spread`](_autosummary/looks.across.html.md#looks.across.Spread) as the probes [`looks.resolve_across()`](_autosummary/looks.html.md#looks.resolve_across) takes.

The join between the two halves of RULE N: this module answers the
set-relative question, and `resolve_across` applies the answer, turning
each `SET_RELATIVE` Look into an `EXTERNAL` one that will not be asked
again against a different set.

* **Parameters:**
  **parameter** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) key the value fills in.
* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### Examples

```pycon
>>> spread = Spread(choices=(Choice('c01', 0.75, 40.0),
...                          Choice('c02', 0.5, 42.0)),
...                 ratio=1.05, log_spread=0.049,
...                 dispersion='full_range', statistic='sharpness')
>>> probes_for(spread, 'scale')
({'scale': 0.75}, {'scale': 0.5})
```

### looks.across.solve_across(candidates, `*`, statistic='sharpness', objective='min_spread', dispersion='full_range', drop=0)

One parameter value per clip, so the set’s measurements sit close together.

* **Parameters:**
  * **candidates** ([`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`Candidate`](_autosummary/looks.across.html.md#looks.across.Candidate)]]) – `{source_id: [Candidate, ...]}` — the grid, already
    measured. This module does not measure; see [`looks.measure`](_autosummary/looks.html.md#looks.measure).
  * **statistic** ([`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'sharpness'`, `'blur'`]) – Which measurement to make consistent.
  * **objective** ([`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'min_spread'`]) – `"min_spread"`, and only that. See [`Objective`](_autosummary/looks.across.html.md#looks.across.Objective).
  * **dispersion** ([`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[`'full_range'`, `'trimmed_range'`]) – `"full_range"` (max/min over every clip) or
    `"trimmed_range"` (allow `drop` clips outside the window).
  * **drop** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – How many clips may sit outside. Only with `trimmed_range`.
* **Raises:**
  [**AcrossError**](_autosummary/looks.across.html.md#looks.across.AcrossError) – If the inputs cannot yield an answer — no clips, a clip
      with an empty grid, measurements that are not comparable with each
      other, a missing or non-positive statistic, or a `drop` that would
      leave nothing to be consistent about.
* **Return type:**
  [`Spread`](_autosummary/looks.across.html.md#looks.across.Spread)

### Examples

Three clips, each with two candidates. The solver picks the combination
whose measurements sit closest together, not the sharpest one each:

```pycon
>>> def stats(source_id, sharpness):
...     return ClipStats(source_id=source_id, stage='post_effect',
...                      instrument='x', luma_space='coded_y',
...                      sample_spec='uniform:5', n_frames=5,
...                      sharpness=sharpness)
>>> got = solve_across({
...     'c01': [Candidate(0.5, stats('c01', 100.0)),
...             Candidate(0.75, stats('c01', 40.0))],
...     'c02': [Candidate(0.5, stats('c02', 42.0)),
...             Candidate(0.75, stats('c02', 20.0))],
...     'c03': [Candidate(0.5, stats('c03', 38.0)),
...             Candidate(0.75, stats('c03', 12.0))],
... })
>>> [(c.source_id, c.value) for c in got.choices]
[('c01', 0.75), ('c02', 0.5), ('c03', 0.5)]
>>> round(got.ratio, 3)
1.105
```

Choosing the sharpest everywhere would have been far worse:

```pycon
>>> round(100.0 / 38.0, 3)
2.632
```


# _autosummary/looks.cache.html.md

# looks.cache

A `.cube` is a build artifact. This is where it gets built, once.

A 33-cube is ~950 KB; the spec that determines it is ~566 bytes of JSON. So a
Look carries the **spec** and a cache carries the **file**, addressed by a hash
of everything that determines its bytes. Two Looks with the same ramp share one
file; a changed ramp cannot reuse a stale one; and nothing that reaches the
bytes is allowed to bypass the address.

Generating rather than downloading is measured, not assumed: 33³ takes 0.141 s
with nothing but the standard library, which beats a network read and needs no
registry, no credentials and no availability.

### Atomicity is the whole difficulty

This package exists to be fanned out — one process per cut, several at once, all
of them wanting the same LUT. Two of them will race, and the loser must not be
able to hand ffmpeg a half-written file. \*\*A half-written `.cube` is not an
error, it is a silently wrong picture\*\*: ffmpeg reads what is there and
interpolates the rest of the lattice from nothing.

So a write is `mkstemp` in the destination directory plus [`os.replace()`](https://docs.python.org/3/library/os.html#os.replace).
A deterministic `<key>.tmp` path is **not** good enough — two writers would
open the same temp file and interleave into it, which is the race in a costume
rather than a fix.

`os.replace` is atomic on both POSIX and Windows, but it is not equally
*total*: \*\*Windows refuses the rename when the destination is open by anyone
else\*\*, where POSIX rename succeeds and leaves the reader on the old inode.
Under the fan-out this package is built for that is a live race, and it made
the Windows leg FLAKY rather than red — which is worse, because a flake gets
re-run rather than read. `_publish()` treats a lost race as the success it
is: the name is a hash of the content, so a writer that lost lost to bytes
identical to its own.

### What is deliberately absent

No eviction, no size cap, no TTL. A content-addressed store where every entry is
reproducible from its key does not need one: deleting the whole directory is
always safe and always correct, which is a stronger property than any policy
would give. [`sweep()`](_autosummary/looks.cache.html.md#looks.cache.sweep) exists for a caller who wants that, and says so.

### Module Attributes

| [`DFLT_CACHE_ENV`](_autosummary/looks.cache.html.md#looks.cache.DFLT_CACHE_ENV)   | Where cubes land when a caller names no directory.                          |
|-------------------------------------------------------------------|-----------------------------------------------------------------------------|
| [`CUBE_SUFFIX`](_autosummary/looks.cache.html.md#looks.cache.CUBE_SUFFIX)      | The extension every entry carries.                                          |
| [`PENDING`](_autosummary/looks.cache.html.md#looks.cache.PENDING)          | The payload key a step uses to say "I need a cube that does not exist yet". |

### Functions

| [`cache_dir`](_autosummary/looks.cache.html.md#looks.cache.cache_dir)([into])                         | Where cubes are kept, resolved in one place.                              |
|--------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|
| [`cube_file`](_autosummary/looks.cache.html.md#looks.cache.cube_file)(spec, \*[, size, title, into])  | Ensure the cube for `spec` exists on disk, and say where.                 |
| [`entries`](_autosummary/looks.cache.html.md#looks.cache.entries)([into])                           | Every cube in the cache.                                                  |
| [`materialize`](_autosummary/looks.cache.html.md#looks.cache.materialize)(plan, \*[, into, name_of])    | Build every artifact this plan asks for, and return a plan that has them. |
| [`materialize_many`](_autosummary/looks.cache.html.md#looks.cache.materialize_many)(specs, \*[, size, into]) | Materialise several specs into one directory.                             |
| [`pending`](_autosummary/looks.cache.html.md#looks.cache.pending)(plan)                             | The cube addresses this plan needs and has not been given.                |
| [`sweep`](_autosummary/looks.cache.html.md#looks.cache.sweep)([into, keep])                       | Delete cached cubes, optionally keeping a set of keys.                    |

### Classes

| [`Materialised`](_autosummary/looks.cache.html.md#looks.cache.Materialised)(path, key, hit)   | One cube on disk, and whether this call is what put it there.   |
|---------------------------------------------------------------------------------|-----------------------------------------------------------------|

### Exceptions

| [`CacheError`](_autosummary/looks.cache.html.md#looks.cache.CacheError)   | The cache could not produce a usable file.   |
|---------------------------------------------------------------|----------------------------------------------|

### looks.cache.CUBE_SUFFIX *= '.cube'*

The extension every entry carries. Part of the filename rather than the key,
so a directory listing is readable and `lut3d=file=` gets what it expects.

### *exception* looks.cache.CacheError

Bases: [`LutError`](_autosummary/looks.lut.html.md#looks.lut.LutError)

The cache could not produce a usable file.

### looks.cache.DFLT_CACHE_ENV *= 'LOOKS_CACHE_DIR'*

Where cubes land when a caller names no directory. Under the user’s cache
dir rather than the package or the working directory, because a build
artifact belongs to the machine, not to the source tree or to whatever
directory a process happened to start in.

### *class* looks.cache.Materialised(path, key, hit)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One cube on disk, and whether this call is what put it there.

`hit` is reported rather than inferred because it is the only way a caller
can tell a cache that is working from one that is silently regenerating —
the file is identical either way, and only the clock differs.

### looks.cache.PENDING *= 'cube_request'*

The payload key a step uses to say “I need a cube that does not exist yet”.
A REQUEST, not a path: `compile_look` writes no files, so a compiled plan
names the artifact it wants and [`materialize()`](_autosummary/looks.cache.html.md#looks.cache.materialize) is what supplies it.

### looks.cache.cache_dir(into=None)

Where cubes are kept, resolved in one place.

`into` wins, then `$LOOKS_CACHE_DIR`, then the platform cache directory.
The directory is created if absent — a cache that refuses to exist is not a
cache.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### looks.cache.cube_file(spec, `*`, size=33, title='looks_gradient_map', into=None)

Ensure the cube for `spec` exists on disk, and say where.

Idempotent and safe to call concurrently. The second caller finds the file
the first one wrote; a caller racing another mid-write finds either the
complete previous file or the complete new one, never a partial.

* **Parameters:**
  * **size** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – The lattice size. Part of the address — a 17-cube and a 33-cube of
    one ramp are different files.
  * **title** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Written into the file’s first line, and therefore into the
    address. See [`looks.lut.cube_key()`](_autosummary/looks.lut.html.md#looks.lut.cube_key).
  * **into** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path), [`None`](https://docs.python.org/3/builtins/constants.html#None)]) – The cache directory. Defaults to [`cache_dir()`](_autosummary/looks.cache.html.md#looks.cache.cache_dir).
* **Return type:**
  [`Materialised`](_autosummary/looks.cache.html.md#looks.cache.Materialised)

### Examples

```pycon
>>> import tempfile
>>> from looks import Ramp
>>> ramp = Ramp.from_hex([(8.2, '#2E0C18'), (100.0, '#FEF0DC')])
>>> with tempfile.TemporaryDirectory() as tmp:
...     first = cube_file(ramp, size=9, into=tmp)
...     again = cube_file(ramp, size=9, into=tmp)
...     (first.hit, again.hit, first.path == again.path)
(False, True, True)
```

It is a path-like, so it goes straight into a filter string:

```pycon
>>> import os
>>> with tempfile.TemporaryDirectory() as tmp:
...     cube = cube_file(ramp, size=9, into=tmp)
...     os.fspath(cube).endswith('.cube')
True
```

### looks.cache.entries(into=None)

Every cube in the cache. Partial writes in flight are not listed.

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]

### looks.cache.materialize(plan, `*`, into=None, name_of=None)

Build every artifact this plan asks for, and return a plan that has them.

`name_of` is how the filter names a cube it was given: by default its
absolute path, so the fragment runs anywhere on this machine. A host that
resolves names itself passes a function of the cube’s path, e.g.
`lambda p: p.relative_to(lut_dir)` for `lut3d=file=<key>.cube`, and
keeps no host path in what it stores (reeleehq/muvid#252). It returns a
string or a path; a path is written with forward slashes on every OS, since
a name is not a Windows path. The name is escaped as the path would have
been. `payload["cube"]` stays the absolute path either way: it is where
the file is, not what to call it, and so a materialised plan’s
`plan_hash` still depends on the folder.

A step’s name is chosen when its cube is built. Giving `name_of` for a
plan already materialised is refused: the request it would rename from is
gone, and ignoring the argument would leave the absolute path in silently.

The split this preserves is the reason it is a separate verb rather than
part of compiling: **\`compile_look\` starts no process and writes no file**,
so a plan is pure data that can be hashed, stored, diffed and sent
somewhere else. Artifacts are what a plan needs to actually *run*, and
acquiring them is a side effect with a directory, a disk and a race in it.

Returns a new plan — the input is left alone, because a caller may well
want to keep the portable one.

Idempotent: a plan with nothing pending is returned unchanged, and running
it twice writes nothing the second time.

### Examples

A plan is built here by hand rather than by [`looks.compile_look()`](_autosummary/looks.html.md#looks.compile_look),
so this example needs no ffmpeg — the point is the verb, and a doctest
that needs a binary is a doctest that does not run in CI.

```pycon
>>> import tempfile
>>> from looks.licence import Tier, terms_for
>>> from looks.spec import ImplRef, LookPlan, Step
>>> impl = ImplRef(effect='gradient_map', backend='ffmpeg',
...                impl='gradient_map.ffmpeg.lut3d',
...                terms=terms_for('ffmpeg')[0])
>>> request = {'stops': [[8.2, '#2E0C18'], [100.0, '#FEF0DC']],
...            'size': 9, 'title': 'demo', 'contrast': 1.0, 'lift': 0.0,
...            'key': 'unused', 'filter_template': 'lut3d=file={file}'}
>>> plan = LookPlan(steps=(Step(effect='gradient_map', impl=impl,
...     tier=Tier.COPYLEFT_TOOL, payload={PENDING: request}),))
>>> len(pending(plan))                      # not built yet
1
>>> with tempfile.TemporaryDirectory() as tmp:
...     ready = materialize(plan, into=tmp)
...     pending(ready) == ()
True
>>> ready.steps[0].payload['filter'].startswith('lut3d=file=')
True
```

A host that names cubes relative to its own folder:

```pycon
>>> with tempfile.TemporaryDirectory() as tmp:
...     named = materialize(plan, into=tmp, name_of=lambda p: p.name)
...     named.steps[0].payload['filter'] == f"lut3d=file={Path(named.steps[0].payload['cube']).name}"
True
```

### looks.cache.materialize_many(specs, `*`, size=33, into=None)

Materialise several specs into one directory.

Deduplicates by address on the way, so a set of Looks sharing a ramp
generates its cube once rather than once per Look.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Materialised`](_autosummary/looks.cache.html.md#looks.cache.Materialised), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.cache.pending(plan)

The cube addresses this plan needs and has not been given.

Empty means the plan is ready to run. This is the question a caller should
ask before handing a plan to a backend, and it is what
[`looks.ffmpeg.vf()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.vf) answers with a refusal rather than a guess.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.cache.sweep(into=None, `*`, keep=None)

Delete cached cubes, optionally keeping a set of keys. Returns what went.

There is no eviction policy and this is not one — it is the caller’s own
decision, made explicit. Every entry is reproducible from its key, so
deleting all of them is always safe; the only cost is regenerating, at
0.141 s per 33-cube.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]


# _autosummary/looks.cli.html.md

# looks.cli

The command line: thin adapters over the library, and no logic of its own.

Every function here converts strings to the library’s types, calls one library
function, and returns something printable. **None of them decides anything.**
If a rule lives in this module it is in the wrong place — a CLI is one surface
among several, and a refusal that only fires on the command line is not a
refusal.

Dispatched with [cw](https://pypi.org/project/cw/), which turns a mapping of
functions into an `argparse` parser by reading their signatures. Under
`cw.MODERN` rather than its argh-compatible default, because this package
annotates with `collections.abc` interfaces and argh recognises `list` and
nothing else — under the default, `looks check scale eq lut3d` bound one token
and reported the rest as unrecognised. Reading `Sequence[str]` as “several
values” is [i2mint/cw#36](https://github.com/i2mint/cw/pull/36), contributed
from here.

Two reasons for `cw` rather than the obvious alternatives, and both are this
package’s own thesis applied to itself:

- **\`argh\` is LGPL-3.0**, and its PyPI metadata `License:` field is *empty* —
  only the shipped `COPYING` / `COPYING.LESSER` pair says so. A package that
  refuses a dependency for a licence nobody’s tooling can see should not import
  one.
- **\`typer\` pulls six packages** into a distribution that declares stdlib only.

`cw` is MIT, declares `dependencies = []`, and — verified — `import cw`
pulls in nothing beyond stdlib: its `argcomplete` and `i2` imports are lazy,
inside the functions that need them. It is an optional extra here regardless,
so `import looks` never reaches it.

Everything below is analysis. The `-f null -` invariant covers the CLI like
everything else, because it goes through the same chokepoint.

> $ looks check scale eq lut3d
> eq
> $ echo $?
> 1

### Module Attributes

| [`EXIT_REFUSED`](_autosummary/looks.cli.html.md#looks.cli.EXIT_REFUSED)   | the whole point is that a script can gate on it, and a refusal that exits 0 is a warning wearing a refusal's clothes.   |
|-----------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------|
| [`COMMANDS`](_autosummary/looks.cli.html.md#looks.cli.COMMANDS)       | The command table.                                                                                                      |

### Functions

| [`check`](_autosummary/looks.cli.html.md#looks.cli.check)(filters, \*[, ffmpeg, quiet])         | Which of these ffmpeg filters exist only in a GPL build?                   |
|----------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`disclaimer`](_autosummary/looks.cli.html.md#looks.cli.disclaimer)()                                | What a tier is, and what it is not.                                        |
| [`env`](_autosummary/looks.cli.html.md#looks.cli.env)([ffmpeg])                               | Report what the ffmpeg on this machine is, and what it may do.             |
| [`flicker`](_autosummary/looks.cli.html.md#looks.cli.flicker)(chain)                              | Can this filter chain flicker? Decided by four probes, not by judgement.   |
| [`main`](_autosummary/looks.cli.html.md#looks.cli.main)([argv])                                | Dispatch the command table.                                                |
| [`measure`](_autosummary/looks.cli.html.md#looks.cli.measure)(clip, \*[, vf, frames])             | Measure a clip, optionally through a filter chain.                         |
| [`motion`](_autosummary/looks.cli.html.md#looks.cli.motion)(keyframes, \*[, output, fps, ...])   | Compile a camera path into an ffmpeg fragment.                             |
| [`place`](_autosummary/looks.cli.html.md#looks.cli.place)(source, target, \*[, mode, backdrop]) | The ffmpeg chain that puts a WxH source into a WxH target.                 |
| [`terms`](_autosummary/looks.cli.html.md#looks.cli.terms)(provider)                             | What is recorded about a provider's licence, and what tier it projects to. |
| [`unverified`](_autosummary/looks.cli.html.md#looks.cli.unverified)()                                | What the licence ledger could NOT verify.                                  |

### looks.cli.COMMANDS *= {'check': <function check>, 'disclaimer': <function disclaimer>, 'env': <function env>, 'flicker': <function flicker>, 'measure': <function measure>, 'motion': <function motion>, 'place': <function place>, 'terms': <function terms>, 'unverified': <function unverified>}*

The command table. A callable value is a command; `cw` reads the signatures.

### looks.cli.EXIT_REFUSED *= 1*

the whole
point is that a script can gate on it, and a refusal that exits 0 is a
warning wearing a refusal’s clothes.

* **Type:**
  What `check` exits with when a filter needs a GPL build. Not 0

### looks.cli.check(filters, `*`, ffmpeg=None, quiet=False)

Which of these ffmpeg filters exist only in a GPL build?

The headline. Prints one name per line and **exits non-zero** if any of them
needs a GPL ffmpeg, so a build script can gate on it.

An unrecognised filter name **raises** rather than reporting it clean: this
check is an allowlist-by-absence, so a typo would otherwise be a computed
false permission.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.disclaimer()

What a tier is, and what it is not.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.env(ffmpeg='ffmpeg')

Report what the ffmpeg on this machine is, and what it may do.

There is not one ffmpeg on a machine — pass `--ffmpeg` to ask a different
one, e.g. the binary a wheel bundled.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.flicker(chain)

Can this filter chain flicker? Decided by four probes, not by judgement.

A verdict of `independent` is **evidence, not proof** — see
[`looks.frame_dependency`](_autosummary/looks.frame_dependency.html.md#module-looks.frame_dependency).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.main(argv=None)

Dispatch the command table. The entry point for `looks ...`.

* **Raises:**
  [**SystemExit**](https://docs.python.org/3/builtins/exceptions.html#SystemExit) – With a message naming the extra, when `cw` is absent. It is
      an optional dependency: `import looks` must stay stdlib-only, so
      the CLI cannot be a hard requirement of the library.
* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### looks.cli.measure(clip, `*`, vf='', frames=5)

Measure a clip, optionally through a filter chain.

Supplying `--vf` makes it a **post-effect** measurement, which is the one
that governs a resolver’s answer — and the two are deliberately not
comparable.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.motion(keyframes, `*`, output=None, fps=None, oversample='1', source=None)

Compile a camera path into an ffmpeg fragment. RULE G’s compile half.

Each keyframe is `T:X,Y,W,H` — a time in seconds and a normalised,
top-left window, which is burns’ convention. Which filter comes out is not
an option here because it is not a matter of taste: a path that changes the
window’s SIZE compiles to `zoompan` (`crop` structurally cannot), and
everything else compiles to `crop`.

`--output` and `--fps` are needed only for a zoom, and `--fps` must be
the SOURCE’s rate: zoompan’s own default silently restamps the clip.

`--oversample auto` enlarges the input of a slow move so it glides instead of
juddering; a whole number asks for an input about that many times the output size, and
adds nothing when the source already has it. `--source`, the incoming frame’s size,
makes both exact.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.place(source, target, `*`, mode='fit', backdrop='000000')

The ffmpeg chain that puts a WxH source into a WxH target.

`target` may be a size (`1920x1080`) or a preset name (`shorts`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.terms(provider)

What is recorded about a provider’s licence, and what tier it projects to.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.cli.unverified()

What the licence ledger could NOT verify.

Printed rather than buried, because an unverified claim asserted as fact is
worse than no claim.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/looks.compile.html.md

# looks.compile

A Look plus a clip plus a binary, compiled into a plan — and re-checked.

[`compile_look()`](_autosummary/looks.compile.html.md#looks.compile.compile_look) is the join: a portable `Look` (what was asked for) meets
a `ClipSpec` (what it is being applied to) and an `FfmpegEnv` (what this
machine can actually do), and the result is a `LookPlan` — a document saying
what will run, at which tier, against which binary.

### An ffmpeg step’s tier belongs to the binary, so the binary is required

An `ImplRef` declares `terms` — what was observed about the implementation.
For an **ffmpeg-backed** implementation that declaration cannot be the whole
answer, because there is not one ffmpeg on a machine: measured here, `PATH`
is 8.1 / GPL-3 / 481 filters while `imageio-ffmpeg`’s bundled binary is 7.1 /
GPL-2 / 484, and the filter sets are non-nested. The same registered
implementation is a different licence position on each.

So the compiler **substitutes the probed binary’s terms** into every ffmpeg
candidate before selection, and selection, the step’s tier, and a later
[`audit()`](_autosummary/looks.compile.html.md#looks.compile.audit) all read that one substituted value. The consequence is that
`env` is **required** for an ffmpeg step: without it the tier is unknown, and
unknown is a refusal rather than a default.

What this deliberately does *not* do is raise a step’s tier because it uses a
GPL-gated filter. [`looks.licence`](_autosummary/looks.licence.html.md#module-looks.licence) settles that —  *“a GPL-gated filter does
not raise the tier; the binary already has it”* — and the mechanism that keeps
an `eq` look off an LGPL build is simpler and stronger: on such a build `eq`
is not compiled in at all, so it is absent from `env.filters` and selection
drops the candidate. A licence ceiling and a missing capability are different
refusals, and [`unmet_filters()`](_autosummary/looks.compile.html.md#looks.compile.unmet_filters) keeps them apart.

### Why [`audit()`](_autosummary/looks.compile.html.md#looks.compile.audit) exists, and why it re-derives instead of reading

A `LookPlan` is data, so it travels: written to a file, sent across a process
boundary, stored in a graph, replayed a week later. Every one of those is a gap
in which the thing that vouched for it stopped being present.

So a plan carries both its [`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy) (the ceiling it was
compiled under) and, on each step, a `tier`. \*\*The audit trusts neither of
them about the step’s actual position.\*\* It goes back to the implementation’s
`terms` — what was *observed* about the licence — and re-derives the tier from
those. A plan whose stored tier disagrees with what its terms classify to is not
a plan with a stale field; it is a plan asserting a position it is not entitled
to, and it is refused by name.

That is the same argument that keeps a tier off `Effect` and off `ImplRef`:
anything that can declare its own tier can declare itself acceptable. A stored
plan is just the version of that with a filesystem in between.

The audit also refuses a plan naming an implementation this process does not
have, or one whose `impl_version` has moved. Both mean the same thing — the
plan describes behaviour this build does not implement — and guessing a
substitute is exactly the failure the version lock exists to prevent.

### Functions

| [`audit`](_autosummary/looks.compile.html.md#looks.compile.audit)(plan, \*[, policy, registry])              | Re-check a plan against its own declared ceiling.                |
|---------------------------------------------------------------------------------------------------|------------------------------------------------------------------|
| [`check_effect_params`](_autosummary/looks.compile.html.md#looks.compile.check_effect_params)(effect[, registry, pix_fmt]) | Refuse parameters no implementation of this effect could honour. |
| [`compile_all`](_autosummary/looks.compile.html.md#looks.compile.compile_all)(looks_, \*\*kwargs)                  | Compile several Looks under one set of arguments.                |
| [`compile_look`](_autosummary/looks.compile.html.md#looks.compile.compile_look)(look, \*[, clip, env, policy, ...]) | Compile a Look into a plan.                                      |
| [`describe`](_autosummary/looks.compile.html.md#looks.compile.describe)(plan)                                   | A plan as a few lines of text — for a CLI, a log, or a review.   |
| [`payloads`](_autosummary/looks.compile.html.md#looks.compile.payloads)(plan[, backend])                        | Every step's payload, optionally for one backend.                |
| [`unmet_filters`](_autosummary/looks.compile.html.md#looks.compile.unmet_filters)(plan, env)                         | Filters this plan needs that this binary does not have.          |

### Exceptions

| [`CompileError`](_autosummary/looks.compile.html.md#looks.compile.CompileError)   | A Look that cannot be compiled against this clip and this binary.   |
|-----------------------------------------------------------------|---------------------------------------------------------------------|
| [`PlanRefused`](_autosummary/looks.compile.html.md#looks.compile.PlanRefused)    | A stored plan that may not be run as it stands.                     |

### *exception* looks.compile.CompileError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A Look that cannot be compiled against this clip and this binary.

### *exception* looks.compile.PlanRefused

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A stored plan that may not be run as it stands. Never a warning.

### looks.compile.audit(plan, `*`, policy=None, registry=None)

Re-check a plan against its own declared ceiling. Raises, or returns None.

Call this on any plan that crossed a boundary — read from a file, received
over a wire, replayed from a graph. It answers one question: \*may this run
here, now, as it stands?\*

Nothing the plan says about its own position is believed. Each step’s tier
is re-derived from the implementation’s `terms` and compared to what the
step claims; a disagreement is a refusal naming the step, not a field to
refresh.

* **Parameters:**
  * **policy** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)]) – The ceiling to check against. Defaults to the plan’s own —
    which is the right default and the weaker check, since a plan
    carrying a permissive policy vouches for itself. Pass your own to
    ask whether it may run under *your* ceiling.
  * **registry** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)]) – Which implementations exist here.
* **Raises:**
  * [**PlanRefused**](_autosummary/looks.compile.html.md#looks.compile.PlanRefused) – If a step names an implementation this process lacks, or
        one whose `impl_version` has moved, or one whose stored tier
        disagrees with its terms.
  * [**LooksLicenceError**](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError) – If a step exceeds the ceiling.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.compile.check_effect_params(effect, registry=EffectRegistry(name='looks', effects=22, implementations=25), `*`, pix_fmt=None)

Refuse parameters no implementation of this effect could honour.

Called before an implementation is chosen, so every implementation of an
effect accepts exactly the same documents. The schema is
the registry’s own declaration (`EffectRegistry.declare_params()`; the
built-ins are [`looks.params.EFFECT_PARAMS`](_autosummary/looks.params.html.md#looks.params.EFFECT_PARAMS)), keyed by EFFECT, never by
implementation: a check that lives inside one compiler is a check the
licence tier can switch off (`contrast` with `amount=-1` was refused on the
LGPL path and emitted `eq=contrast=-1.0` on the GPL one). Rule 29b says the
tier must not decide what the viewer sees; it must not decide whether the
document is accepted either.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.compile.compile_all(looks_, \*\*kwargs)

Compile several Looks under one set of arguments.

A convenience with one real property: it compiles **all or none**. A
partially-compiled batch invites a caller to run the half that worked,
which for a set-relative Look is precisely the mistake `resolve_across`
exists to prevent.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.compile.compile_look(look, `*`, clip=None, env=None, policy=None, probe={}, registry=None, assume_color_space=None)

Compile a Look into a plan. No process is started and no file is written.

* **Parameters:**
  * **look** ([`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)) – What was asked for. Portable data.
  * **clip** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ClipSpec`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec)]) – What it is being applied to. Needed by any effect whose answer
    depends on the frame — its absence is only an error if an effect
    asks for it. Its `pix_fmt` is what the first step receives, and
    what each later one receives as far as bit depth goes while every
    step before it keeps depth (`EffectRegistry.register`’s
    `keeps_depth`) and the format is one measured to survive that
    ([`looks.params.DEPTH_CARRIED_FORMATS`](_autosummary/looks.params.html.md#looks.params.DEPTH_CARRIED_FORMATS)). Those steps’ parameters are checked against it:
    a `curves` whose x-points share one code value is refused
    (issues #33, #52).
  * **env** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)]) – Which binary. When given, an implementation whose filters this
    build lacks is dropped from selection rather than discovered at
    run time.
  * **policy** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)]) – The ceiling. Defaults to the Look’s own.
  * **probe** ([`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]) – Measurements that [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) parameters resolve
    against.
  * **registry** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)]) – Which implementations exist. Defaults to
    [`looks.registry.REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY).
  * **assume_color_space** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Rule 22’s escape. The colour space (a
    `ClipSpec.color_space` name such as `"bt709"`) to declare when
    the clip does not say; it is recorded on the plan’s clip
    (`color_assumed`) and so moves `plan_hash`. Ignored when the
    clip declares its own.
* **Warns:**
  **looks.stages.StageOrderWarning** – If the Look departs from the canonical
  stage order. It is never reordered, and never a refusal unless the
  caller escalates the warning.
* **Return type:**
  [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan)
* **Returns:**
  A [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan) holding no live callables — the runner
  resolves each step’s code from the registry by key.
* **Raises:**
  * [**CompileError**](_autosummary/looks.compile.html.md#looks.compile.CompileError) – If a step only takes RGB and the clip’s colour space is
        undeclared (rule 22) and not assumed. ffmpeg would pick a matrix
        for it, and on some builds picks wrongly.
  * [**CompileError**](_autosummary/looks.compile.html.md#looks.compile.CompileError) – If an effect’s parameters are refused by its schema,
        and a step the clip’s depth reaches also against `clip.pix_fmt`.
  * [**CompileError**](_autosummary/looks.compile.html.md#looks.compile.CompileError) – If an effect has no admissible implementation. The
        message says which constraint emptied the pool, because “no
        implementation available” alone is the least useful refusal in the
        package.
  * [**LooksLicenceError**](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError) – If the selected implementation exceeds
        the ceiling. Selection already filters by policy, so this fires
        only when nothing admissible existed.

### looks.compile.describe(plan)

A plan as a few lines of text — for a CLI, a log, or a review.

Deliberately not a round-trippable format. Serialisation is
[`looks.spec.plan_to_dict()`](_autosummary/looks.spec.html.md#looks.spec.plan_to_dict)’s job, and a second one would be a second
thing to keep in sync.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.compile.payloads(plan, backend=None)

Every step’s payload, optionally for one backend.

The reading surface for a stored plan: an `ffmpeg` payload is fully
inspectable, so this is how a caller sees the exact filtergraph a plan
stands for without running anything.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.compile.unmet_filters(plan, env)

Filters this plan needs that this binary does not have.

Separate from [`audit()`](_autosummary/looks.compile.html.md#looks.compile.audit) on purpose: a licence refusal is about what a
caller may do, and a missing filter is about what a machine can do. They
fail for different reasons, are fixed by different people, and collapsing
them produces a message that helps neither.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]


# _autosummary/looks.environment.html.md

# looks.environment

What the ffmpeg on *this* machine actually is, and what it can actually do.

Two questions, two authorities, and they are not interchangeable:

- **What licence does this binary carry?** `ffmpeg -L`. Nothing else.
- **Which filters does it have?** `ffmpeg -filters`. Nothing else.

Both of those sentences are load-bearing, and both were established by
measurement rather than by reading documentation.

`ffmpeg -L` prints a licence statement produced by a compile-time `#if`
cascade in `fftools/opt_common.c`. That matters because the more obvious
source — the `configuration:` line in `ffmpeg -version` — is \*editable by
whoever built the binary\*, and at least one widely-installed wheel does edit
the licence conclusion out of it. PyAV’s bundled FFmpeg patches `configure`
to move `libx264`/`libx265` out of `EXTERNAL_LIBRARY_GPL_LIST`, so its
`avutil_license()` reports “LGPL version 3 or later” while `otool -L` shows
GPL `libx264` and `libx265` actually linked. A licence check that trusts a
self-report is not a check; `-L`’s cascade is the least-editable statement a
binary makes about itself, and even it is only evidence, not proof.

`ffmpeg -h filter=NAME` looks like a capability probe and is not one: on
ffmpeg 8.1 an unknown filter prints `Unknown filter 'x'.` and then, verbatim,
`Exiting with exit code 0`. Every filter would test as present. So
availability comes from parsing the `-filters` table.

And the rule that ties them together: \*\*anything this module cannot determine
is reported as unknown, and unknown is a refusal upstream.\*\* A build whose
licence line matches nothing known is not “probably LGPL”; it is unknown. The
functions here never guess and never raise on a merely-absent ffmpeg — they
return a [`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv) that says so, because a caller diagnosing a missing
binary needs a value it can inspect, not a traceback.

\*\*There is not one ffmpeg on a machine, and the difference is not a version
number.\*\* Measured on this one: `PATH` carries ffmpeg 8.1, GPL-**3**, 481
filters; the binary `imageio-ffmpeg` ships inside site-packages is ffmpeg 7.1,
GPL-**2**, 484 filters — and the two filter sets are **non-nested**. Only PATH
has `colordetect`, `premultiply_dynamic`, `transpose_vt`,
`yadif_videotoolbox`; only the bundled one has `ass`, `drawtext`, `pp`,
`subtitles`, `vidstabdetect`, `vidstabtransform`, `zscale`. So neither
“the ffmpeg version” nor “the ffmpeg licence” is a single fact about a machine.

The rule that follows is the important one: \*\*a caller passes the environment
in; nothing downstream may call\*\* [`probe()`](_autosummary/looks.environment.html.md#looks.environment.probe) **for itself.** A compiled Look
is valid against *one* [`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv), not against a machine, and a
component that probes on its own behalf silently binds to whichever binary
happened to be first on `PATH` — which, for anything invoked through moviepy,
is not the one the user is looking at.

Nothing here executes a filter, decodes a frame, or writes a file. It runs
`ffmpeg` three times with no input and parses text.

```pycon
>>> env = probe()
>>> env.licence
<Licence.GPL3: 'gpl3'>
>>> env.has_filter('lut3d')
True
```

### Module Attributes

| [`DFLT_PROBE_TIMEOUT_S`](_autosummary/looks.environment.html.md#looks.environment.DFLT_PROBE_TIMEOUT_S)   | these are trivial commands, so exceeding it means something is wrong (a network filesystem, a binary that hangs on a missing dylib) and we would rather say "unknown" than block a caller forever.   |
|-------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`DFLT_FFMPEG`](_autosummary/looks.environment.html.md#looks.environment.DFLT_FFMPEG)            | The default binary name, looked up on `PATH`.                                                                                                                                                        |
| [`GATES_PATH`](_autosummary/looks.environment.html.md#looks.environment.GATES_PATH)             | Where the committed gate table lives, relative to this package.                                                                                                                                      |
| [`LICENCE_ORDER`](_autosummary/looks.environment.html.md#looks.environment.LICENCE_ORDER)          | Permissiveness order, most permissive first.                                                                                                                                                         |

### Functions

| [`gates`](_autosummary/looks.environment.html.md#looks.environment.gates)()                         | The committed table of FFmpeg's own licence gates, extracted from source.                                                          |
|----------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| [`gpl_only_filters`](_autosummary/looks.environment.html.md#looks.environment.gpl_only_filters)()              | Filter names FFmpeg gates behind `--enable-gpl`.                                                                                   |
| [`known_filters`](_autosummary/looks.environment.html.md#looks.environment.known_filters)()                 | Every filter name FFmpeg n8.1 declares — the universe [`needs_gpl()`](_autosummary/looks.environment.html.md#looks.environment.needs_gpl) checks against. |
| [`needs_gpl`](_autosummary/looks.environment.html.md#looks.environment.needs_gpl)(filters, \*[, known]) | Which of `filters` exist only in a GPL build, in the order given.                                                                  |
| [`parse_configuration`](_autosummary/looks.environment.html.md#looks.environment.parse_configuration)(text)       | Pull the `configuration:` line out of `ffmpeg -version` output.                                                                    |
| [`parse_filters`](_autosummary/looks.environment.html.md#looks.environment.parse_filters)(text)             | Extract filter names from `ffmpeg -filters` output.                                                                                |
| [`parse_licence`](_autosummary/looks.environment.html.md#looks.environment.parse_licence)(text)             | Classify `ffmpeg -L` output.                                                                                                       |
| [`probe`](_autosummary/looks.environment.html.md#looks.environment.probe)([ffmpeg, timeout])        | Interrogate one ffmpeg binary.                                                                                                     |

### Classes

| [`EnvFingerprint`](_autosummary/looks.environment.html.md#looks.environment.EnvFingerprint)(path, version, licence, ...)       | The part of an environment that determines pixels, as comparable data.   |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)([path, version, licence, filters, ...]) | One machine's ffmpeg, as far as it can be determined without running it. |
| [`Licence`](_autosummary/looks.environment.html.md#looks.environment.Licence)(\*values)                                 | What licence an ffmpeg build carries, as `ffmpeg -L` reports it.         |

### Exceptions

| [`UnknownFilter`](_autosummary/looks.environment.html.md#looks.environment.UnknownFilter)   | A filter name that is not in any known universe.   |
|------------------------------------------------------------------|----------------------------------------------------|

### looks.environment.DFLT_FFMPEG *= 'ffmpeg'*

The default binary name, looked up on `PATH`.

### looks.environment.DFLT_PROBE_TIMEOUT_S *= 20.0*

these are trivial
commands, so exceeding it means something is wrong (a network filesystem, a
binary that hangs on a missing dylib) and we would rather say “unknown” than
block a caller forever.

* **Type:**
  How long any single probe subprocess may take. Generous

### *class* looks.environment.EnvFingerprint(path, version, licence, filters_digest)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The part of an environment that determines pixels, as comparable data.

A [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan) is compiled against **one binary**, whose
filter set and licence are part of what decides the output — so a plan says
which one, and this enters its hash. The portable artifact is the `Look`;
the plan is deliberately not portable, and this is the field that says so.

[`filters_digest`](_autosummary/looks.environment.html.md#looks.environment.EnvFingerprint.filters_digest) is a hash rather than the set itself: the set is ~481
names, a plan is a document, and “which filters existed” only ever needs to
be compared, never read.

#### path

The resolved binary. Two ffmpegs on one machine is the normal
case, not the exotic one.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### version

Its version line.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### licence

What `ffmpeg -L` said.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### filters_digest

SHA-256 over the sorted filter names.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### Examples

```pycon
>>> a = EnvFingerprint(path='/usr/bin/ffmpeg', version='8.1',
...                    licence='gpl3', filters_digest='abc')
>>> a == EnvFingerprint(path='/usr/bin/ffmpeg', version='8.1',
...                     licence='gpl3', filters_digest='abc')
True
```

#### *classmethod* from_dict(d)

Rebuild a fingerprint from [`to_dict()`](_autosummary/looks.environment.html.md#looks.environment.EnvFingerprint.to_dict) output.

* **Return type:**
  [`EnvFingerprint`](_autosummary/looks.environment.html.md#looks.environment.EnvFingerprint)

#### to_dict()

A JSON-able form, for a plan’s serialisation and its hash.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* looks.environment.FfmpegEnv(path=None, version=None, licence=Licence.UNKNOWN, filters=frozenset({}), configuration=None, notes=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One machine’s ffmpeg, as far as it can be determined without running it.

#### path

Resolved path to the binary, or `None` if none was found.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### version

The version string from `ffmpeg -version`’s first line, or
`None`.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### licence

What `ffmpeg -L` says. `Licence.UNKNOWN` whenever the
output matched nothing known, the binary was absent, or the probe
failed — three different reasons, one honest answer.

* **Type:**
  [`Licence`](_autosummary/looks.environment.html.md#looks.environment.Licence)

#### filters

Every filter name `ffmpeg -filters` listed. Empty when the
probe failed, which is why [`available`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv.available) exists to tell “no
filters” apart from “did not look”.

* **Type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### configuration

The raw `configuration:` line, kept for diagnostics
only. **Never** read it to decide a licence — it is editable by the
builder, which is the whole reason [`licence`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv.licence) comes from
`-L`.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

#### notes

Human-readable reasons anything above is missing.

* **Type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### *property* available *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether an ffmpeg binary was found and answered at all.

Distinct from “has no filters”: a probe that could not run leaves
[`filters`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv.filters) empty too, and a caller must be able to tell those
apart before concluding anything.

#### fingerprint()

The comparable summary a compiled plan records.

* **Raises:**
  [**RuntimeError**](https://docs.python.org/3/builtins/exceptions.html#RuntimeError) – The probe did not run. A fingerprint of an
      environment nobody looked at would make two plans compiled
      against unknown binaries compare equal, which is the false
      direction.
* **Return type:**
  [`EnvFingerprint`](_autosummary/looks.environment.html.md#looks.environment.EnvFingerprint)

### Examples

```pycon
>>> FfmpegEnv().fingerprint()
Traceback (most recent call last):
...
RuntimeError: cannot fingerprint an ffmpeg that did not answer...
```

#### has_filter(name)

Whether `name` is in this build’s filter table.

Always `False` when the probe did not run — check [`available`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv.available)
first if the difference matters to you.

### Examples

```pycon
>>> FfmpegEnv(filters=frozenset({'lut3d'})).has_filter('lut3d')
True
>>> FfmpegEnv(filters=frozenset({'lut3d'})).has_filter('eq')
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### missing(names)

Which of `names` this build does not have, in the order given.

### Examples

```pycon
>>> env = FfmpegEnv(filters=frozenset({'lut3d', 'curves'}))
>>> env.missing(['lut3d', 'eq', 'boxblur'])
('eq', 'boxblur')
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.environment.GATES_PATH *= PosixPath('/home/runner/work/looks/looks/looks/data/ffmpeg_gates.json')*

Where the committed gate table lives, relative to this package.

### looks.environment.LICENCE_ORDER *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Licence](_autosummary/looks.environment.html.md#looks.environment.Licence), ...]* *= (Licence.LGPL21, Licence.LGPL3, Licence.GPL2, Licence.GPL3, Licence.NONFREE)*

Permissiveness order, most permissive first. `Licence.UNKNOWN` is
absent on purpose — see [`Licence`](_autosummary/looks.environment.html.md#looks.environment.Licence).

### *class* looks.environment.Licence(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What licence an ffmpeg build carries, as `ffmpeg -L` reports it.

Ordered from most to least permissive by [`LICENCE_ORDER`](_autosummary/looks.environment.html.md#looks.environment.LICENCE_ORDER). `UNKNOWN`
is deliberately *not* on that ladder: it is not a position between two
others, it is the absence of a position, and it must refuse rather than
compare.

### *exception* looks.environment.UnknownFilter

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A filter name that is not in any known universe.

Raised rather than ignored, because [`needs_gpl()`](_autosummary/looks.environment.html.md#looks.environment.needs_gpl) is an
**allowlist-by-absence**: a name it does not recognise carries no gate, so
silently returning “not GPL” for a typo, a wrong case, a filter from a newer
ffmpeg, or one an extraction never enumerated is a *computed* false
permission — at exactly the point the licence tier enters. That is the one
direction this package may never fail in.

### looks.environment.gates()

The committed table of FFmpeg’s own licence gates, extracted from source.

**A filter is GPL-gated two ways, and a grep finds only one of them.**
*Directly*, when its `_filter_deps` line contains the literal `gpl`
(33 filters, `eq` among them). *Indirectly*, when its deps name an
external library that is itself in `EXTERNAL_LIBRARY_GPL_LIST` — enabling
the filter then forces `--enable-gpl` transitively, with no `gpl` token
anywhere on its own line. Five filters are in that second class:
`frei0r`, `frei0r_src`, `rubberband`, `vidstabdetect`,
`vidstabtransform`.

Missing them is a **false permission**, which is the dangerous direction:
`vidstabtransform` is stabilisation, i.e. a perfectly plausible
normalisation effect for this package, and the naive extraction tiers it
permissive. The first version of this table did exactly that; it was caught
by an adversarial review rather than by any test, which is why the two
classes are now stored separately and asserted separately.

This is what FFmpeg’s `configure` *declares*, not what the local binary
*has* — the two answer different questions, and both are needed. The table
says an effect written with `eq` could never run on a clean-room LGPL
build; [`probe()`](_autosummary/looks.environment.html.md#looks.environment.probe) says whether the binary in front of you happens to have
it. Collapsing them makes every purely-LGPL Look unrunnable on every
Homebrew ffmpeg on earth, since those are all GPL builds.

### Examples

```pycon
>>> g = gates()
>>> 'eq' in g['gpl_filters']
True
>>> 'geq' in g['gpl_filters']      # relicensed in FFmpeg 4.3
False
>>> 'lut3d' in g['gpl_filters']
False
>>> 'libx264' in g['external_gpl']
True
```

* **Return type:**
  [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`object`](https://docs.python.org/3/builtins/functions.html#object)]

### looks.environment.gpl_only_filters()

Filter names FFmpeg gates behind `--enable-gpl`.

### Examples

```pycon
>>> f = gpl_only_filters()
>>> {'eq', 'boxblur', 'cropdetect'} <= f
True
>>> f & {'lut3d', 'curves', 'colorlevels', 'geq'}
frozenset()
```

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.environment.known_filters()

Every filter name FFmpeg n8.1 declares — the universe [`needs_gpl()`](_autosummary/looks.environment.html.md#looks.environment.needs_gpl) checks against.

Extracted from `libavfilter/allfilters.c`, which declares one `extern`
per filter regardless of build flags, so it covers filters the local binary
does not have. That is the right universe: a name absent from *this* build
is still a real filter with a real gate, and refusing it would be a false
alarm, while a name absent from *FFmpeg* is a typo and must raise.

### Examples

```pycon
>>> u = known_filters()
>>> {'eq', 'lut3d', 'vidstabtransform', 'geq'} <= u
True
>>> 'nosuchfilter' in u
False
>>> len(u) > 500
True
```

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.environment.needs_gpl(filters, `*`, known=None)

Which of `filters` exist only in a GPL build, in the order given.

The point of the package in one function: a chain that reaches for the
obvious grade filter is not portable to an LGPL build, and nothing in the
ffmpeg CLI will tell you, because the binary you are holding runs it fine.

**Every name is validated first, and an unrecognised one raises.** This
function is an allowlist-by-absence — a name carrying no gate is reported
GPL-free — so without the check a typo, a wrong case, or a filter from a
newer ffmpeg is a *computed false permission*. That is not a hypothetical:
before the check, `needs_gpl(['nosuchfilter'])` and `needs_gpl(['EQ'])`
both returned `()`.

* **Parameters:**
  * **filters** ([`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Filter names, in the order they appear in a chain.
  * **known** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]) – The universe to validate against. Pass
    [`FfmpegEnv.filters`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv.filters) to also catch a name this build does not
    have; the default is [`known_filters()`](_autosummary/looks.environment.html.md#looks.environment.known_filters), every filter FFmpeg
    n8.1 declares.
* **Raises:**
  [**UnknownFilter**](_autosummary/looks.environment.html.md#looks.environment.UnknownFilter) – A name is not in `known`.
* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### Examples

```pycon
>>> needs_gpl(['scale', 'eq', 'lut3d', 'boxblur'])
('eq', 'boxblur')
>>> needs_gpl(['curves', 'colorlevels', 'lut3d'])
()
```

A name that is not a filter raises rather than reporting GPL-free:

```pycon
>>> needs_gpl(['nosuchfilter'])
Traceback (most recent call last):
...
looks.environment.UnknownFilter: not known ffmpeg filters: ['nosuchfilter']...
```

Case matters, because it matters to ffmpeg:

```pycon
>>> needs_gpl(['EQ'])
Traceback (most recent call last):
...
looks.environment.UnknownFilter: not known ffmpeg filters: ['EQ']...
```

### looks.environment.parse_configuration(text)

Pull the `configuration:` line out of `ffmpeg -version` output.

Diagnostics only. See [`FfmpegEnv.configuration`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv.configuration) for why this must
never decide a licence.

### Examples

```pycon
>>> parse_configuration("ffmpeg version 8.1\nconfiguration: --enable-gpl\n")
'--enable-gpl'
>>> parse_configuration("ffmpeg version 8.1\n") is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.environment.parse_filters(text)

Extract filter names from `ffmpeg -filters` output.

The samples below are **verbatim** ffmpeg output, not hand-written — an
invented sample is a test of the regex against itself, which is how the
first version of this parser passed its doctests while returning zero
filters from the real binary.

### Examples

Two-character flags, as ffmpeg 8.1 emits them:

```pycon
>>> eight = '''Filters:
...   T.. = Timeline support
...   .S. = Slice threading
...   ------
...  TS aap               AA->A      Apply Affine Projection algorithm.
...  .. abench            A->A       Benchmark part of a filtergraph.
...  TS lut3d             V->V       Adjust colors using a 3D LUT.
... '''
>>> sorted(parse_filters(eight))
['aap', 'abench', 'lut3d']
```

Three-character flags, as older builds emit them:

```pycon
>>> six = ' TSC lut3d            V->V       Adjust colors using a 3D LUT.'
>>> sorted(parse_filters(six))
['lut3d']
```

The legend lines are rejected because they carry no io signature:

```pycon
>>> parse_filters('  T.. = Timeline support')
frozenset()
```

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.environment.parse_licence(text)

Classify `ffmpeg -L` output.

Most-restrictive-first, because the licence names are prefixes of one
another: a permissive-first scan matches “GNU General Public License” inside
the GPLv3 text and reports GPLv2. Anything unmatched is
`Licence.UNKNOWN` — never a default, never a guess.

### Examples

```pycon
>>> parse_licence("ffmpeg is free software; ... GNU General Public "
...               "License as published by ... either version 3")
<Licence.GPL3: 'gpl3'>
>>> parse_licence("... GNU Lesser General Public License ... version 2.1")
<Licence.LGPL21: 'lgpl2.1'>
>>> parse_licence("this build is nonfree and unredistributable")
<Licence.NONFREE: 'nonfree'>
>>> parse_licence("")
<Licence.UNKNOWN: 'unknown'>
>>> parse_licence("Copyright (c) somebody, all rights reserved")
<Licence.UNKNOWN: 'unknown'>
```

* **Return type:**
  [`Licence`](_autosummary/looks.environment.html.md#looks.environment.Licence)

### looks.environment.probe(ffmpeg='ffmpeg', `*`, timeout=20.0)

Interrogate one ffmpeg binary. Three subprocess calls, no input, no output.

Returns a [`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv) in every case, including when `ffmpeg` is not
installed — the absence of a binary is a fact about the machine, and a
caller diagnosing it needs a value rather than an exception.

* **Parameters:**
  * **ffmpeg** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Binary name (looked up on `PATH`) or an explicit path.
  * **timeout** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Seconds allowed per probe call.
* **Return type:**
  [`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)

### Examples

```pycon
>>> env = probe('a-binary-that-does-not-exist')
>>> env.available
False
>>> env.licence
<Licence.UNKNOWN: 'unknown'>
>>> env.notes[0]
"no 'a-binary-that-does-not-exist' on PATH"
```


# _autosummary/looks.fflex.html.md

# looks.fflex

ffmpeg’s filtergraph text, read the way ffmpeg reads it: the parse beside the escape.

[`looks.ffmpeg.escape_filter_value()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.escape_filter_value) writes filtergraph text; this module reads
it, so one package defines both directions and a consumer that gates on a fragment
reads it with the rules `looks` writes with. The lexer began as muvid’s
`muvid/footage/fflex.py` (reeleehq/muvid#278) and moved here with its rationale
and measurements (reeleehq/looks#68).

**The contract: ffmpeg resolves a filter’s argument text at TWO levels.**

1. The graph parser (`av_get_token` over the whole chain) splits links on the commas
   it reads as separators and resolves ONE level of escapes (a backslash escapes the
   next character) and single quotes (copied literally): [`significant()`](_autosummary/looks.fflex.html.md#looks.fflex.significant),
   [`split_significant()`](_autosummary/looks.fflex.html.md#looks.fflex.split_significant) (`sep=","`), [`links()`](_autosummary/looks.fflex.html.md#looks.fflex.links), [`filter_names()`](_autosummary/looks.fflex.html.md#looks.fflex.filter_names).
2. The option parser then splits that resolved text on `:` and resolves a SECOND
   level per value: [`options()`](_autosummary/looks.fflex.html.md#looks.fflex.options) does level 1 first and returns option-level
   text; a caller reading a value passes it through [`unquote()`](_autosummary/looks.fflex.html.md#looks.fflex.unquote), which is level 2.

Reading one level where ffmpeg reads two lets a graph-escaped colon through as part
of one value while ffmpeg reads it as a separator. An unclosed fragment (an open
quote, a dangling backslash) is a [`FilterSyntaxError`](_autosummary/looks.fflex.html.md#looks.fflex.FilterSyntaxError), not a character to
refuse: it would swallow the text a caller splices after it.

Pure and stdlib-only, like the rest of the package.

### Functions

| [`significant`](_autosummary/looks.fflex.html.md#looks.fflex.significant)(s)            | Yield `(index, char)` for each character ffmpeg reads as SYNTAX.         |
|----------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`unquote`](_autosummary/looks.fflex.html.md#looks.fflex.unquote)(s)                | `s` as ffmpeg's tokenizer resolves it — escapes applied, quotes removed. |
| [`first_unescaped`](_autosummary/looks.fflex.html.md#looks.fflex.first_unescaped)(s, chars) | The first character of `chars` in `s` that ffmpeg would read as syntax.  |
| [`strip_unescaped`](_autosummary/looks.fflex.html.md#looks.fflex.strip_unescaped)(s)        | Trim whitespace from the ends — but only whitespace ffmpeg would trim.   |
| [`split_significant`](_autosummary/looks.fflex.html.md#looks.fflex.split_significant)(s, sep) | `s` split on the `sep` characters ffmpeg reads as SEPARATORS.            |
| [`links`](_autosummary/looks.fflex.html.md#looks.fflex.links)(look)               | Each link of the chain as `(filter name, argument string)`.              |
| [`filter_names`](_autosummary/looks.fflex.html.md#looks.fflex.filter_names)(look)        | The filter each link of the chain names, as ffmpeg will resolve it.      |
| [`options`](_autosummary/looks.fflex.html.md#looks.fflex.options)(args, positional) | One link's arguments as `{option name: value}`, ffmpeg's way.            |

### Exceptions

| [`FilterSyntaxError`](_autosummary/looks.fflex.html.md#looks.fflex.FilterSyntaxError)(char)   | A look fragment that is not lexically CLOSED.   |
|----------------------------------------------------------------------------|-------------------------------------------------|

### *exception* looks.fflex.FilterSyntaxError(char)

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A look fragment that is not lexically CLOSED. Carries the open character.

### looks.fflex.filter_names(look)

The filter each link of the chain names, as ffmpeg will resolve it.

Splits on the commas ffmpeg reads as separators (not on the ones inside a
quoted expression), then takes each link’s name token — everything before its
first significant `=`, minus a `@instance` label — and resolves it through
[`unquote()`](_autosummary/looks.fflex.html.md#looks.fflex.unquote).

Only **unescaped** whitespace is trimmed, because that is the only kind
ffmpeg trims: `hue =s=0` works (rc=0), while `\ hue=s=0` names the
filter *space-h-u-e* and fails with “No such filter: ‘ hue’” (rc=8). Both
measured. A plain `.strip()` here resolved the second to `hue` and
accepted it — harmless, since ffmpeg then refused it, but it also meant the
gate and the binary disagreed about what a fragment says, which is the one
thing a gate must not do.

```pycon
>>> filter_names("scale=2,hue=s=0")
['scale', 'hue']
>>> filter_names("crop=x='min(a,b)':y=0,zoompan=d=1")
['crop', 'zoompan']
>>> filter_names(r"\m\e\t\a\d\a\t\a=mode=print")
['metadata']
>>> filter_names("hue@grade=s=0")
['hue']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.fflex.first_unescaped(s, chars)

The first character of `chars` in `s` that ffmpeg would read as syntax.

```pycon
>>> first_unescaped("scale=2,hue=s=0", "[];") is None
True
>>> first_unescaped("[0:v]scale=2", "[];")
'['
>>> first_unescaped(r"lut3d=file=a\[b\].cube", "[];") is None
True
>>> first_unescaped("lut3d=file='a[b].cube'", "[];") is None
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.fflex.links(look)

Each link of the chain as `(filter name, argument string)`.

```pycon
>>> links("scale=2,hue=s=0")
[('scale', '2'), ('hue', 's=0')]
>>> links("null")
[('null', '')]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]

### looks.fflex.options(args, positional)

One link’s arguments as `{option name: value}`, ffmpeg’s way.

`args` is the link’s text as it sits in the filtergraph, and ffmpeg reads it
at TWO levels: the graph parser (`av_get_token` over the whole argument
string) resolves one level of escapes and quotes, and only THEN does the option
parser split on `:` and resolve a second level per value. So the graph level
is resolved here first, and each returned value is the OPTION-level text — what
`av_get_token` will unescape once more (callers that read a value
[`unquote()`](_autosummary/looks.fflex.html.md#looks.fflex.unquote) it, which is that second level). Splitting the graph-level
text instead let a graph-escaped colon through as one value while ffmpeg read
it as a separator: `lut3d=interp=nearest\:file=/elsewhere.cube` passed the
gate as `{interp: ...}` and loaded a cube from outside the LUT folder, and
`pad=w=1920:h=1080:color=black\:aspect=1/30` reached `pad`’s `aspect`
past a geometry gate (both measured on ffmpeg 9.0.1 and 6.1.6; muvid#252
review).

Two rules taken from libavfilter’s `process_options` rather than from
intuition, and both change the answer:

- an argument with no `=` is POSITIONAL, filling the next slot of
  `positional` (the option list in declaration order, aliases collapsed);
- **positional slots stop being offered after the first named argument**, so
  a bare argument after a `key=value` one goes to `overflow` and is
  REFUSED rather than read as a later slot. \*\*Not because ffmpeg agrees —
  because the two builds this fleet runs do not agree with each other:\*\*

  | fragment           | ffmpeg 9.0.1   | ffmpeg 6.1.6   |
  |--------------------|----------------|----------------|
  | `scale=w=100:8000` | rc=234         | **100x8000**   |
  | `scale=w=8000:100` | rc=234         | **8000x100**   |
  | `scale=100:h=8000` | 100x8000       | 100x8000       |

  9.0.1 discards the remaining shorthand (“No option name near ‘8000’”); 6.1.6
  fills the next slot. A gate that picked either reading would be wrong on the
  other binary, and on 6.1.6 it would be wrong in the dangerous direction —
  reading `scale=w=8000:100` as `{w: 100}` accepts a fragment that renders
  8000 px wide. So this is a hole where it is dropped, not merely an
  over-refusal: without the rule the trailing bare argument refills slot 0 and
  **overwrites** the named `w`.

Later assignments win, as `av_opt_set` does.

Returns `(options, overflow)`. `overflow` is one `(value, after_named)`
per positional argument that found no slot — **reported rather than dropped**,
which is the half the first pass got wrong. `positional` may stop at the slots
a caller classifies, so a bare argument past the end is not a triviality: `pad`’s `aspect` is its seventh slot, and
`pad=1920:1080:0:0:black:init:1/30` reaches it without naming it. Silently
dropping slot 7 is what let that fragment through.

An EMPTY argument string declares nothing, which is a case rather than a
triviality: `scale` and `pad` with no arguments at all are legal ffmpeg
(rc=0, frame unchanged — measured), and reading their absent `w` as the
empty string made the gate refuse a fragment the binary accepts. Note this is
the whole list being empty; an empty value *within* a list (`scale=:100`)
is left alone, because ffmpeg refuses that too (“Cannot parse expression for
width: ‘’”, rc=234) and the gate agreeing is the point.

```pycon
>>> options("8000:8000", ("w", "h"))
({'w': '8000', 'h': '8000'}, [])
>>> options("w=8000:h=8000", ("w", "h"))
({'w': '8000', 'h': '8000'}, [])
>>> options("1:0:0:1:640x360:25", ("zoom", "x", "y", "d", "s", "fps"))[0]["s"]
'640x360'
>>> options("", ("w", "h"))
({}, [])
>>> options("64:48:0:0:black", ("w", "h", "x", "y"))[1]
[('black', False)]
>>> options("w=100:8000", ("w", "h"))
({'w': '100'}, [('8000', True)])
>>> options(r"interp=nearest\:file=/x.cube", ("file",))[0]
{'interp': 'nearest', 'file': '/x.cube'}
>>> options("enable='between(t,0,1)'", ("file",))[0]
{'enable': 'between(t,0,1)'}
>>> options(r"enable=between(t\,0\,1)", ("file",))[0]
{'enable': 'between(t,0,1)'}
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]]]

### looks.fflex.significant(s)

Yield `(index, char)` for each character ffmpeg reads as SYNTAX.

Models both of ffmpeg’s escape mechanisms, because modelling only one is a
silent hole: `av_get_token` treats `\` as escaping the next character
**and** copies everything between single quotes literally — inside quotes a
backslash is an ordinary character and a terminator is swallowed. So
`crop=x='min(a,b)'` is ONE filter, not two, and a check that walks only
backslashes splits it in the middle.

* **Raises:**
  [**FilterSyntaxError**](_autosummary/looks.fflex.html.md#looks.fflex.FilterSyntaxError) – if the fragment ends inside a quote, or on a dangling
      backslash. Neither is a character to refuse — it is the fragment
      failing to be CLOSED, which is exactly what “one chain spliceable by
      comma” requires: an open quote swallows the `,format=yuv420p[a];[1:`
      the transition site appends, and a trailing backslash escapes the
      splice’s own comma. Both render fine alone and restructure the graph
      beside a transition (measured: ffmpeg exits 234 with
      `No option name near 'v]scale=...'`).

Yields every character whose syntactic role ffmpeg will honour — i.e. all of
them except the ones an escape or a quoted run hides:

```pycon
>>> "".join(c for _, c in significant("scale=2,hue=s=0"))
'scale=2,hue=s=0'
>>> "".join(c for _, c in significant(r"lut3d=file=a\[b\].cube"))
'lut3d=file=ab.cube'
>>> "".join(c for _, c in significant("crop=x='min(a,b)'"))
'crop=x='
```

### looks.fflex.split_significant(s, sep)

`s` split on the `sep` characters ffmpeg reads as SEPARATORS.

The one splitter for both of a filter chain’s levels — `,` between links,
`:` between one link’s arguments — so a quoted expression survives both.
Written once rather than twice because the second copy is where the two stop
agreeing about what a fragment says.

```pycon
>>> split_significant("scale=2,hue=s=0", ",")
['scale=2', 'hue=s=0']
>>> split_significant("w='min(iw,2)':h=100", ":")
["w='min(iw,2)'", 'h=100']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.fflex.strip_unescaped(s)

Trim whitespace from the ends — but only whitespace ffmpeg would trim.

A plain `.strip()` here removed an ESCAPED space and left the backslash
that escaped it, so `hue\ =s=0` became `hue\` and the lexer raised
`FilterSyntaxError("\\")` from outside the caller’s try/except: a lexically
closed look refused with a message that was a single backslash, reaching an
caller as the whole explanation.

```pycon
>>> strip_unescaped("  hue  ")
'hue'
>>> strip_unescaped(r"hue\ ")
'hue\\ '
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.fflex.unquote(s)

`s` as ffmpeg’s tokenizer resolves it — escapes applied, quotes removed.

Needed for the *name* half of [`filter_names()`](_autosummary/looks.fflex.html.md#looks.fflex.filter_names), and its role is to
**widen** what the allowlist accepts, not to secure it. An earlier version of
this docstring had that backwards — it claimed a raw-text compare “would be
bypassed” by `'metadata'` or `\m\e\t\a\d\a\t\a`. Measured, it is not:
against an ALLOWLIST a raw compare fails **closed**, because neither spelling
is a member either. What a raw compare loses is the legitimate direction —
`h\ue=s=0` resolves to the allowed `hue` and would be refused.

| spelling                     | raw compare   | with `unquote`   |
|------------------------------|---------------|------------------|
| `metadata=mode=print:file=…` | refused       | refused          |
| `\m\e\t\a\d\a\t\a=…`         | refused       | refused          |
| `h\ue=s=0`  (legitimate)     | **refused**   | accepted         |

The security comes from the caller’s allowlist being a closed set. Stating that
correctly matters: a reader who believes this function is the guard could
“simplify” by dropping the allowlist and keeping the normalisation, which is
the one edit that would reopen the hole.

```pycon
>>> unquote(r"h\ue")
'hue'
>>> unquote("'hue'")
'hue'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/looks.ffmpeg.html.md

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
[`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy) refuses at selection — it is an ordering, so that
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

| [`OPTION_LEVEL_SPECIALS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.OPTION_LEVEL_SPECIALS)      | Characters the **option** parser gives meaning to, within one filter's arguments.                                                                                                                                                |
|-----------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`GRAPH_LEVEL_SPECIALS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.GRAPH_LEVEL_SPECIALS)       | Characters the **filtergraph** parser gives meaning to across the graph: `,` chains, `;` separates, `[]` delimit pad labels, `\\` and `'` do that parser's quoting.                                                              |
| [`EDGE_WHITESPACE`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.EDGE_WHITESPACE)            | What ffmpeg's `av_get_token` trims from both ends of a token unless escaped.                                                                                                                                                     |
| [`RGB_DOMAIN_FILTERS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RGB_DOMAIN_FILTERS)         | Filters that only take RGB, so ffmpeg converts YUV to RGB and back around them.                                                                                                                                                  |
| [`YUV_DOMAIN_FILTERS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.YUV_DOMAIN_FILTERS)         | Filters that only take YUV (or gray), so ffmpeg converts an RGB input to YUV and back around them, with a matrix nothing declares: the mirror of [`RGB_DOMAIN_FILTERS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RGB_DOMAIN_FILTERS), issue #56. |
| [`RGB_RUN`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RGB_RUN)                    | The two kinds of run `vf` wraps in the clip's colour matrix.                                                                                                                                                                     |
| [`YUV_RUN`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.YUV_RUN)                    | The two kinds of run `vf` wraps in the clip's colour matrix.                                                                                                                                                                     |
| [`RGB_ONLY_IMPL_VERSION`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RGB_ONLY_IMPL_VERSION)      | The version of an implementation that sits in an RGB-only run.                                                                                                                                                                   |
| [`YUV_ONLY_IMPL_VERSION`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.YUV_ONLY_IMPL_VERSION)      | The version of a YUV-only implementation, since `vf` declares the matrix around it on an RGB clip (issue #56), which moves that clip's pixels.                                                                                   |
| [`LUTYUV_FIXED_REVISION`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.LUTYUV_FIXED_REVISION)      | The revision of an implementation whose `lutyuv` became depth-independent and stopped clamping chroma (issue #63): its pixels moved on clips above 8 bits and on chroma outside 16..240.                                         |
| [`CONTRAST_PIVOT_8BIT`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.CONTRAST_PIVOT_8BIT)        | the mid grey `eq` turns about.                                                                                                                                                                                                   |
| [`LUTYUV_DEPTH_SCALE`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.LUTYUV_DEPTH_SCALE)         | 1, 4, 16, 256 at 8, 10, 12, 16 bits.                                                                                                                                                                                             |
| [`LUTYUV_CHROMA_UNTOUCHED`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.LUTYUV_CHROMA_UNTOUCHED)    | `lutyuv`'s chroma left as it is.                                                                                                                                                                                                 |
| [`SETSAR_MAX`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.SETSAR_MAX)                 | `setsar`'s largest allowed rational term.                                                                                                                                                                                        |
| [`LABEL_NAMESPACE`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.LABEL_NAMESPACE)            | Prefix of the pad labels a branching effect uses internally, so they stay clear of a host's own (`[a]`, `[bg]`: note 05, label rule 2).                                                                                          |
| [`RIPPLE_HARMONIC`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_HARMONIC)            | Weight of the second horizontal harmonic against the first.                                                                                                                                                                      |
| [`RIPPLE_SPEEDS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_SPEEDS)              | Phase speeds of the two horizontal harmonics, radians per second.                                                                                                                                                                |
| [`RIPPLE_VERTICAL`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_VERTICAL)            | Vertical wander, as a fraction of the horizontal amplitude.                                                                                                                                                                      |
| [`RIPPLE_VERTICAL_WAVELENGTH`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_VERTICAL_WAVELENGTH) | Wavelength of the vertical wander along x, as a fraction of the width.                                                                                                                                                           |
| [`RIPPLE_VERTICAL_SPEED`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_VERTICAL_SPEED)      | Phase speed of the vertical wander, radians per second.                                                                                                                                                                          |
| [`RIPPLE_BLOOM_SIGMA`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_BLOOM_SIGMA)         | The bloom's blur, as a fraction of the frame's height (14 px at 576).                                                                                                                                                            |
| [`RIPPLE_BLOOM_GAIN`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_BLOOM_GAIN)          | a luma gain, and a lift as a fraction of `lutyuv`'s `maxval`.                                                                                                                                                                    |
| [`RIPPLE_BLOOM_PLANES`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RIPPLE_BLOOM_PLANES)        | luma and both chroma, never alpha, so a transparent edge is not softened by the glow.                                                                                                                                            |

### Functions

| [`escape_filter_value`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.escape_filter_value)(value)     | Escape a value for use as a filter option inside a filtergraph.               |
|---------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`filter_string`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.filter_string)(name[, options]) | One filter, with its options escaped.                                         |
| [`gated`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.gated)(fragment, at)            | Restrict a fragment to a span, using ffmpeg's own timeline support.           |
| [`has_scale_matrix`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.has_scale_matrix)(color_space)  | Whether a declared colour space names a matrix `scale` knows.                 |
| [`is_rgb_domain`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.is_rgb_domain)(filters)         | Whether any of these ffmpeg filters only takes RGB.                           |
| [`is_rgb_pix_fmt`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.is_rgb_pix_fmt)(pix_fmt)        | Whether a pixel format is RGB; an undeclared one reads as not.                |
| [`is_yuv_domain`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.is_yuv_domain)(filters)         | Whether any of these ffmpeg filters only takes YUV.                           |
| [`matrix_wrap`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.matrix_wrap)(clip)              | The `scale` that makes a YUV<->RGB conversion use the clip's own matrix.      |
| [`register_defaults`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.register_defaults)([registry])  | Register the built-in ffmpeg effects.                                         |
| [`split_filters`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.split_filters)(fragment)        | A chain into its filters, splitting on the commas ffmpeg reads as separators. |
| [`vf`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.vf)(plan, \*[, gate])           | A whole plan as one `-vf` fragment: input-index-free, splice-ready.           |

### Exceptions

| [`FfmpegBackendError`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.FfmpegBackendError)   | A step that cannot be expressed as a filter fragment.   |
|-----------------------------------------------------------------------|---------------------------------------------------------|

### looks.ffmpeg.CONTRAST_PIVOT_8BIT *= 128*

the mid grey `eq` turns about.

* **Type:**
  Contrast’s pivot in 8-bit code values

### looks.ffmpeg.EDGE_WHITESPACE *= ' \\n\\t\\r'*

What ffmpeg’s `av_get_token` trims from both ends of a token unless escaped.

### *exception* looks.ffmpeg.FfmpegBackendError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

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
[`RGB_DOMAIN_FILTERS`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.RGB_DOMAIN_FILTERS), issue #56. Measured on 6.1 and 9.0 by sweeping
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
[`matrix_wrap()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.matrix_wrap): `"unknown"` (what ffprobe prints for an untagged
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
compiler and [`vf()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.vf) read the flag, never this list.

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
which is what it always was. [`looks.compile.compile_look()`](_autosummary/looks.compile.html.md#looks.compile.compile_look) refuses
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
[`looks.compile.compile_look()`](_autosummary/looks.compile.html.md#looks.compile.compile_look) uses.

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
  [`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)

### looks.ffmpeg.split_filters(fragment)

A chain into its filters, splitting on the commas ffmpeg reads as separators.

A comma inside a filter option is escaped (rule 21; this package’s own
[`escape_filter_value()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.escape_filter_value) produces it routinely) or sits in a single-quoted
run. Splitting on every comma cuts *inside* an expression: the shipped
`gamma` effect compiles to `lutrgb=r=maxval*pow(val/maxval\,0.833333):...`,
and the naive split turned that into an unparseable chain. This is
[`looks.fflex.split_significant()`](_autosummary/looks.fflex.html.md#looks.fflex.split_significant) on `","`, so it reads a fragment with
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
  [**FilterSyntaxError**](_autosummary/looks.fflex.html.md#looks.fflex.FilterSyntaxError) – (a `ValueError`) when the fragment ends
      inside a quote or on a dangling backslash: it is not a closed chain,
      and would swallow whatever is spliced after it.

### looks.ffmpeg.vf(plan, `*`, gate=True)

A whole plan as one `-vf` fragment: input-index-free, splice-ready.

The seam every consumer asked for is one string — `muvid` splices it into
the filter chain `_render_part` already builds, and that only works if
nothing here names a stream.

Every YUV<->RGB conversion the chain needs is declared in the clip’s matrix
([`matrix_wrap()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.matrix_wrap)): around RGB-only steps on any clip, and around
YUV-only ones on an RGB clip (issue #56). An RGB clip that declares no
YUV matrix (`gbr` is the honest tag for one) is not refused for a YUV-only
step, unlike rule 22: ffmpeg then makes both conversions with one guess,
and an identity round trip measured 1/255.

* **Raises:**
  [**FfmpegBackendError**](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.FfmpegBackendError) – If a step’s filter fragment is not lexically closed
      (an open quote or a dangling backslash), if a step is not ffmpeg-backed, or is gated to a
      span its filter cannot honour. The second is why
      [`timeline`](_autosummary/looks.spec.html.md#looks.spec.ImplRef.timeline) exists: `zoompan` and
      `elbg` carry no timeline support, so an `at` on them would be
      accepted by the string and ignored by the binary.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/looks.frame_dependency.html.md

# looks.frame_dependency

Can this effect flicker? Answered by measurement, not by judgement.

The flagship look’s central claim is that it is \*frame-independent by
construction\* — one fixed LUT, no temporal state — so it **cannot** flicker,
which is the failure mode of every per-frame palette quantiser and of the
non-commercial cartoon models. That claim is worth something only if it can be
checked, and it turns out to reduce to **two ffmpeg probes and a comparison**.

Two questions, two probes, and each isolates one hazard:

1. **Does the effect vary with time?** Apply it to a *looped still* and diff
   consecutive output frames. A constant input can only produce a changing
   output if the effect reads the clock or the frame index. Measured: `noise`
   with the `t` flag moves 82–85/255; `lut3d`, `curves`, `gblur`, `deband` and
   `noise` *without* `t` move 0.
2. **Does the effect adapt to frame content?** Apply it to a source whose
   *left half is constant* while its *right half changes*, then look only at the
   left half. A content-independent effect leaves it alone; one that adapts to
   global statistics changes it, because the statistics moved. Measured:
   `normalize` moves the constant half by **219/255**; `lut3d`, `curves`,
   `gblur` move 0.

Question 2 is the one that matters. **A content-adaptive effect flickers** —
its output for an unchanged pixel depends on what else is in the frame, so a
pixel that never moves still shimmers as the shot changes around it.

### Three things this probe gets wrong if you build it naively

Each cost a false reading before it was fixed, and each fails **silently**.

- \*\*The varying half must actually move the statistic the effect adapts to,
  and no single source moves them all.\*\* This is the deepest limitation here,
  and it is measured rather than theorised. A first version used `testsrc2`,
  which always spans the full luma range and therefore never moves a min/max —
  `normalize` read **0**, a false negative saying “cannot flicker” about an
  effect that can. A *fading* half moves the range and `normalize` jumps to
  **219**. But the fade leaves the colour histogram nearly alone, so `elbg` — a
  vector quantiser, adaptive by definition — still read **0**. A *hue-cycling*
  half moves the histogram and catches `elbg` at 5–8 — while missing
  `normalize` entirely, because it does not move the range.

  So **two** content probes run and the verdict is the larger. The pair is not
  provably complete: an effect adapting to a statistic neither probe moves
  reads independent. See *What this does not answer*.
- **Chroma subsampling bleeds across the seam.** In `yuv420p` a chroma sample
  is shared between the constant and varying halves, so the boundary column
  changes for reasons that have nothing to do with the effect. `yuv444p` plus a
  margin removes it.
- **\`tblend=difference\` of identical frames is not zero in RGB.** Black in
  limited-range YUV is 16, so a difference computed in RGB and then measured by
  `signalstats` reads 16 everywhere. Filters that need RGB (`lut3d`, `curves`)
  force that conversion, so the format is pinned on **both** sides of the
  effect under test.

### What this does not answer

**Some temporal filters, once.** A third probe catches the common case by
running two sequences that differ only *before* a shared textured tail:
`tmix=frames=3` shows **146**/255 in the tail and `hqdn3d` shows 2. `tblend`
and `atadenoise` both read **0** there, for structural reasons: `tblend`
consumes two input frames per output frame, so its memory of the
perturbation lands in the frame the trim skips, and `atadenoise` never
averages in a black-against-white difference, only one within its threshold.
Two more graphs close that (issue #59): a perturbation *mid-sequence*, large
and small, with every other frame compared by timestamp. `tblend` now reads
110/255, `atadenoise` 2/255, every stateless filter measured still 0, on 6.1
and 9.0.

Temporal filters stay refused for an unrelated and stronger reason anyway:
**every temporal filter is out of scope**, because the execution model this
package serves renders one bounded ffmpeg *per cut*, so a temporal filter
meets a hard discontinuity at every cut.

\*\*And an `INDEPENDENT` verdict is evidence, not proof.\*\* It says: none of the
probes could make this effect change a pixel it should not have touched. An
effect adapting to a statistic none of them moves would pass, and so would a
temporal filter whose memory reaches beyond the frames sampled.
That is why the flagship look’s claim does **not** rest on this module — a
fixed per-pixel lookup with no state cannot depend on anything else, which is a
*structural* argument, and the measurement corroborates it rather than
substituting for it. Use [`classify()`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.classify) to catch an effect that flickers; do
not use it to certify one that does not, unless you also have the structural
argument.

Every process here goes through `looks._run`, and every one is an
`ffprobe` reading filter metadata — no pixel ever leaves ffmpeg, so the
`-f null -` invariant is preserved by construction rather than by care.

### Module Attributes

| [`PROBE_SIZE`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.PROBE_SIZE)               | Probe geometry.                                                                                                                                                                             |
|---------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`SEAM_MARGIN`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.SEAM_MARGIN)              | How far in from the seam the constant half is sampled, in pixels.                                                                                                                           |
| [`NOISE_FLOOR`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.NOISE_FLOOR)              | A difference at or below this (out of 255) is treated as no change.                                                                                                                         |
| [`UNDETERMINED`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.UNDETERMINED)             | Convenience alias for the value that means "no answer".                                                                                                                                     |
| [`FLICKER_FREE`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.FLICKER_FREE)             | The classes that cannot produce flicker.                                                                                                                                                    |
| [`DETERMINISM_PROBE_FRAMES`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.DETERMINISM_PROBE_FRAMES) | How many frames the determinism probe examines.                                                                                                                                             |
| [`TEMPORAL_PROBE_FRAMES`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.TEMPORAL_PROBE_FRAMES)    | How many frames of the shared tail the temporal probe examines.                                                                                                                             |
| [`TEMPORAL_NUDGE`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.TEMPORAL_NUDGE)           | inside the band `atadenoise` averages (it skips pixels that differ by more than its threshold, about 5/255 by default), so a black/white perturbation is never averaged in and this one is. |
| [`MID_PROBE_HEAD_FRAME`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.MID_PROBE_HEAD_FRAME)     | any but frame 0, which the tail opens with (see `_mid_perturbation_probe()`).                                                                                                               |

### Functions

| [`assert_flicker_free`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.assert_flicker_free)(chain, \*\*kwargs)   | Raise unless `chain` provably cannot flicker.   |
|-------------------------------------------------------------------------------------------|-------------------------------------------------|
| [`classify`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.classify)(chain, \*[, ffprobe, timeout])  | Measure what `chain` depends on.                |

### Classes

| [`Dependency`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.Dependency)(\*values)                            | What an effect's output depends on, worst case.         |
|--------------------------------------------------------------------------------------------------|---------------------------------------------------------|
| [`DependencyReport`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.DependencyReport)(dependency[, time_delta, ...]) | What the two probes measured, and what follows from it. |

### looks.frame_dependency.DETERMINISM_PROBE_FRAMES *= 20*

How many frames the determinism probe examines.

**Twenty, and the number is measured rather than chosen.** Detecting
randomness is itself probabilistic: two runs of a stochastic filter can agree
by chance, and the more frames you compare the less likely that is across all
of them. On `elbg` (a vector quantiser whose default `seed=-1` re-randomises
every instantiation), detection rate over eight repeats:

> 3 frames -> 1/6      8 frames -> 7/8      20 frames -> 8/8      40 -> 8/8

An earlier six-repeat sample read 6/6 at eight frames and set the constant
there; a fuller sample found 7/8, and the flake surfaced as an intermittent
test. **That is the same probabilistic-detection point one level up** — a
small sample can agree by chance too.

The consequence, and it is the honest framing of this whole verdict: a
`NONDETERMINISTIC` result is a proof, but its **absence is not**. An effect
random in one pixel per ten thousand would pass at any frame count here.

### *class* looks.frame_dependency.Dependency(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What an effect’s output depends on, worst case.

Ordered by how badly each behaves across a cut:

- `INDEPENDENT` — the same input pixel gives the same output pixel,
  always. Cannot flicker. This is what the flagship look is.
- `INDEPENDENT` — no probe could make the effect touch a pixel it
  should not have. **Evidence, not proof** — see the module docstring.
  A pixel-local map and a small spatial filter both land here, and for the
  flicker question that is the right grouping: neither can flicker.
- `TIME_VARYING` — output depends on the frame index or clock.
  Deterministic and reproducible, but it changes: film grain is the wanted
  case.
- `CONTENT_ADAPTIVE` — output depends on the frame’s global
  statistics. **This flickers**, and it is the class the whole
  frame-independence argument is about.
- `TEMPORAL` — output at frame *n* depends on frames before it.
  Structurally incompatible with the execution model this package serves:
  the consumer renders one bounded ffmpeg **per cut**, so a temporal filter
  meets a hard discontinuity at every cut and produces an artefact at every
  one of them.
- `NONDETERMINISTIC` — two applications of the effect to the SAME
  input disagree. A reproducibility hazard rather than a flicker one: a
  re-render produces a different picture. Detected first, because it
  invalidates every other probe here.
- [`UNDETERMINED`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.UNDETERMINED) — a probe could not run. Never a synonym for
  independent.

### *class* looks.frame_dependency.DependencyReport(dependency, time_delta=None, content_delta=None, temporal_delta=None, determinism_delta=None, note='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What the two probes measured, and what follows from it.

#### dependency

The verdict.

* **Type:**
  [`Dependency`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.Dependency)

#### time_delta

Largest change between consecutive output frames on a
constant input, out of 255.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### content_delta

Largest change in the constant half when the rest of the
frame changed, out of 255.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### temporal_delta

Largest change in a shared tail when the frames BEFORE
it differed, out of 255.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### determinism_delta

Largest disagreement between two applications of the
effect to the SAME input, out of 255. Nonzero means the effect is
random, and every other number in this report is then meaningless.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### can_flicker

Whether the verdict admits flicker. `None` when
undetermined — **not** `False`, because “we could not tell” and
“it cannot” are different answers and only one of them is a
guarantee.

#### note

Why, when something could not be measured.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### *property* can_flicker *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[bool](https://docs.python.org/3/builtins/functions.html#bool)]*

Whether the chain can flicker; `None` while the dependency is undetermined.

### looks.frame_dependency.FLICKER_FREE *= frozenset({Dependency.INDEPENDENT})*

The classes that cannot produce flicker.

### looks.frame_dependency.MID_PROBE_HEAD_FRAME *= 3*

any but frame 0, which
the tail opens with (see `_mid_perturbation_probe()`).

* **Type:**
  Which `testsrc2` frame opens the mid-sequence probe

### looks.frame_dependency.NOISE_FLOOR *= 1*

A difference at or below this (out of 255) is treated as no change.
Not zero: a filter that round-trips through another pixel format can move a
value by one without depending on anything.

### looks.frame_dependency.PROBE_SIZE *= (32, 64)*

Probe geometry. Small on purpose — the classification is about *whether* a
value changes, not by how much, so resolution buys nothing and costs time.

### looks.frame_dependency.SEAM_MARGIN *= 12*

How far in from the seam the constant half is sampled, in pixels.

A spatial effect legitimately reads pixels near the boundary, so without a
margin every blur reads as content-adaptive. The margin cannot be made large
enough for *every* spatial effect — a Gaussian’s support runs to about 3
sigma, so `gblur=sigma=4` crosses 8 px and `sigma=10` would cross any margin
this probe can afford.

That residual error is **conservative**: an over-wide spatial filter is
reported as `CONTENT_ADAPTIVE`, i.e. “can flicker” about something that
cannot. For a refusal engine that is the safe direction — the unsafe one is
calling an adaptive effect independent. Widen the margin (and the probe) if a
specific broad filter needs a correct verdict.

### looks.frame_dependency.TEMPORAL_NUDGE *= 6*

inside the
band `atadenoise` averages (it skips pixels that differ by more than its
threshold, about 5/255 by default), so a black/white perturbation is never
averaged in and this one is. Measured: `atadenoise` 2/255, stateless 0.

* **Type:**
  The small perturbation of the mid-sequence probe, in luma codes

### looks.frame_dependency.TEMPORAL_PROBE_FRAMES *= 3*

How many frames of the shared tail the temporal probe examines.

Small on purpose, and this is the subtle part: the probe only detects a
temporal effect if the frames it samples still have the perturbation inside
their memory window. Trimming further in makes every temporal filter read as
independent — measured, `tmix=frames=3` read 0 when sampling began 3 frames
after the perturbation and 146/255 when it began 1 frame after.

### looks.frame_dependency.UNDETERMINED *= Dependency.UNDETERMINED*

Convenience alias for the value that means “no answer”.

### looks.frame_dependency.assert_flicker_free(chain, \*\*kwargs)

Raise unless `chain` provably cannot flicker.

\*\*What a pass means, precisely: the probes could not make this effect
depend on anything they varied.\*\* It is not a proof of frame independence —
a temporal filter whose memory reaches beyond the frames sampled would
pass. For an effect whose class
matters, pair this with the structural argument (a stateless per-pixel
lookup cannot depend on anything else) or with a declared class this
function is used to *falsify*.

An `UNDETERMINED` verdict **raises**: “we could not tell” must not be
reported as “it cannot”, which is the same unknown-is-a-refusal rule the
licence tier follows, applied to the other guarantee this package makes.

* **Raises:**
  [**AssertionError**](https://docs.python.org/3/builtins/exceptions.html#AssertionError) – The chain can flicker, or could not be shown not to.
* **Return type:**
  [`DependencyReport`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.DependencyReport)

### looks.frame_dependency.classify(chain, `*`, ffprobe='ffprobe', timeout=120.0)

Measure what `chain` depends on.

* **Parameters:**
  * **chain** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – An ffmpeg filter chain, as it would appear in `-vf`.
  * **ffprobe** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Binary name or path.
  * **timeout** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Seconds per probe.
* **Return type:**
  [`DependencyReport`](_autosummary/looks.frame_dependency.html.md#looks.frame_dependency.DependencyReport)

### Examples

```pycon
>>> classify('lut3d=look.cube').dependency
<Dependency.INDEPENDENT: 'independent'>
>>> classify('normalize').can_flicker
True
```


# _autosummary/looks.geometry.html.md

# looks.geometry

Where a source frame lands inside a target frame. Pure arithmetic.

No I/O, no media library, no ffmpeg, no numpy. Every function here is total:
give it two sizes and a mode and it answers, with no file open and nothing
decoded. That is what lets one answer drive an ffmpeg filter chain, a moviepy
composite, a CSS `object-fit` preview, or a cost estimate — and it is why the
geometry tier can be a *spec* rather than a call.

**The rounding rule is part of the answer, not an implementation detail.**
`mixing` and moviepy truncate; ffmpeg’s `force_original_aspect_ratio` rounds.
On real inputs they disagree: 1920x1080 into 1080x1920 gives `1080/(16/9) =
607.5`, which truncates to **607** and rounds to **608**. One pixel row, and a
total black-to-white difference at the seam. A spec whose rendered result
depends on which backend read it is not a spec, so the rule travels inside the
[`Placement`](_autosummary/looks.geometry.html.md#looks.geometry.Placement).

The three modes are the ones `mixing` already had, and they answer three
different questions:

- `stretch` — fill the target exactly, distorting. The only mode that changes
  the aspect ratio.
- `fit` — the whole source is visible; the target is padded. Nothing is lost.
- `fill` — the target is covered; the source is cropped. Nothing is padded.

`mixing`’s fourth, `social`, is not a fourth mode: it is `fit` with a
blurred, dimmed copy of the source behind it instead of a solid colour. That is
a [`Backdrop`](_autosummary/looks.geometry.html.md#looks.geometry.Backdrop), and separating the two is what lets a caller put a blurred
backdrop behind a `fill` or a solid colour behind a `social` layout without
a fifth mode appearing.

```pycon
>>> placement(Size(1920, 1080), Size(1080, 1920), mode="fit").scale
Size(width=1080, height=607)
>>> placement(Size(1920, 1080), Size(1080, 1920), mode="fit",
...           rounding="exact_half_away").scale
Size(width=1080, height=608)
```

### Module Attributes

| [`DFLT_ROUNDING`](_autosummary/looks.geometry.html.md#looks.geometry.DFLT_ROUNDING)            | How a non-integer size is resolved.                                                                                                  |
|---------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------|
| [`DFLT_BACKDROP_BLUR_SIGMA`](_autosummary/looks.geometry.html.md#looks.geometry.DFLT_BACKDROP_BLUR_SIGMA) | Backdrop defaults, transcribed from `mixing.resize_to_dimensions`'s `method="social"` branch so the extracted version reproduces it. |
| [`SOCIAL_SIZES`](_autosummary/looks.geometry.html.md#looks.geometry.SOCIAL_SIZES)             | Named target sizes.                                                                                                                  |
| [`Backdrop`](_autosummary/looks.geometry.html.md#looks.geometry.Backdrop)                 | What fills the part of the target the placed frame does not cover.                                                                   |

### Functions

| [`center_box`](_autosummary/looks.geometry.html.md#looks.geometry.center_box)(inner, outer)                           | `inner` centred in `outer`, halving with the floor `mixing` used.                    |
|-----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------|
| [`ffmpeg_chain`](_autosummary/looks.geometry.html.md#looks.geometry.ffmpeg_chain)(placement, \*[, backdrop])            | The resolved `scale,crop,pad` chain for one placement.                               |
| [`placement`](_autosummary/looks.geometry.html.md#looks.geometry.placement)(source, target, \*[, mode, rounding])    | The full geometric answer for one clip.                                              |
| [`reframe`](_autosummary/looks.geometry.html.md#looks.geometry.reframe)(source, target, \*[, mode, backdrop, ...]) | [`placement()`](_autosummary/looks.geometry.html.md#looks.geometry.placement) plus a backdrop.        |
| [`scaled_size`](_autosummary/looks.geometry.html.md#looks.geometry.scaled_size)(source, target, \*[, mode, rounding])  | The size the source is scaled to, before any crop or pad.                            |
| [`snap_even`](_autosummary/looks.geometry.html.md#looks.geometry.snap_even)(size)                                    | Both axes rounded **down** to even — the yuv420p requirement.                        |
| [`social_size`](_autosummary/looks.geometry.html.md#looks.geometry.social_size)(name)                                  | Resolve a [`SOCIAL_SIZES`](_autosummary/looks.geometry.html.md#looks.geometry.SOCIAL_SIZES) preset name. |

### Classes

| [`Blurred`](_autosummary/looks.geometry.html.md#looks.geometry.Blurred)([sigma, dim])                         | A blurred, dimmed copy of the source, scaled to cover — the "social" look.   |
|------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------|
| [`Box`](_autosummary/looks.geometry.html.md#looks.geometry.Box)(x, y, width, height)                      | An axis-aligned pixel box, top-left origin, y downwards.                     |
| [`Placement`](_autosummary/looks.geometry.html.md#looks.geometry.Placement)(source, target, scale[, crop, ...]) | Scale the source to `scale`, take `crop` out, put it at `offset`.            |
| [`Reframe`](_autosummary/looks.geometry.html.md#looks.geometry.Reframe)(placement[, backdrop])                | A placement plus what fills the part of the target it does not cover.        |
| [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)(width, height)                           | A pixel size.                                                                |
| [`Solid`](_autosummary/looks.geometry.html.md#looks.geometry.Solid)([rgb])                                  | A flat colour behind the placed frame.                                       |

### Exceptions

| [`GeometryError`](_autosummary/looks.geometry.html.md#looks.geometry.GeometryError)   | A size or mode that cannot produce a placement.   |
|------------------------------------------------------------------|---------------------------------------------------|

### looks.geometry.Backdrop

What fills the part of the target the placed frame does not cover.

alias of [`Solid`](_autosummary/looks.geometry.html.md#looks.geometry.Solid) | [`Blurred`](_autosummary/looks.geometry.html.md#looks.geometry.Blurred)

### *class* looks.geometry.Blurred(sigma=15.0, dim=0.7)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A blurred, dimmed copy of the source, scaled to cover — the “social” look.

This is `mixing`’s `method="social"`, separated from the fit mode so that
the two compose. Its defaults reproduce that branch.

### Examples

```pycon
>>> Blurred().sigma, Blurred().dim
(15.0, 0.7)
```

### *class* looks.geometry.Box(x, y, width, height)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

An axis-aligned pixel box, top-left origin, y downwards.

Deliberately **not** `burns.Rect`: that one is normalised to `[0, 1]`
over a source image and interpolates over time. This one is integer pixels
in one frame and does not move. The distinction is the same one that keeps
the two packages apart — `burns` owns *authored* geometry over time,
`looks` owns geometry *derived* from a pair of sizes.

### Examples

```pycon
>>> Box(240, 0, 1439, 1080).size
Size(width=1439, height=1080)
```

#### *property* size *: [Size](_autosummary/looks.geometry.html.md#looks.geometry.Size)*

The dimensions as a [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size).

### looks.geometry.DFLT_BACKDROP_BLUR_SIGMA *= 15.0*

Backdrop defaults, transcribed from `mixing.resize_to_dimensions`’s
`method="social"` branch so the extracted version reproduces it.

### looks.geometry.DFLT_ROUNDING *: [Literal](https://docs.python.org/3/library/typing.html#typing.Literal)['exact_floor', 'exact_half_away']* *= 'exact_floor'*

How a non-integer size is resolved. \*\*Both names carry the arithmetic domain,
not just the tie-break\*\*, because the ambiguous word is what produced a bug.

`"exact_floor"` reproduces `mixing.resize_to_dimensions`: the floor of an
exact rational. `"exact_half_away"` reproduces ffmpeg’s
`force_original_aspect_ratio`, which is `av_rescale` with
`AV_ROUND_NEAR_INF` — half **away from zero**, on exact int64 rationals.

Both are computed with integer arithmetic. An earlier version used
`int(round(value))` on a float, which is Python’s half-to-**even** — a
different rule that disagrees with ffmpeg on **6 of 4000** ordinary
source/target pairs, and the one doctest that had been chosen
(1920x1080 -> 1080x1920, 607 against 608) is precisely a case where the
divergence is invisible because 608 happens to be even. Float truncation had
the same latent problem for `floor`: a `Placement` that renders differently
depending on who reads it is exactly what carrying the rule was meant to
prevent.

### *exception* looks.geometry.GeometryError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A size or mode that cannot produce a placement.

### *class* looks.geometry.Placement(source, target, scale, crop=None, offset=None, rounding='exact_floor')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Scale the source to `scale`, take `crop` out, put it at `offset`.

`crop` and `offset` are `None` when that pass is a no-op, so a
backend emits nothing for it rather than an identity filter. That matters
for more than tidiness: an identity `scale` still resamples, and a chain
that resamples when it did not need to loses detail for free.

`rounding` is carried, not assumed — see the module docstring.

### Examples

```pycon
>>> p = placement(Size(641, 481), Size(1920, 1080), mode="fill")
>>> p.scale
Size(width=1920, height=1440)
>>> p.crop
Box(x=0, y=180, width=1920, height=1080)
>>> p.offset is None
True
```

#### *property* resamples *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether this placement actually changes the pixel grid.

### Examples

```pycon
>>> placement(Size(64, 36), Size(64, 36)).resamples
False
>>> placement(Size(64, 36), Size(128, 72)).resamples
True
```

### *class* looks.geometry.Reframe(placement, backdrop=Solid())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A placement plus what fills the part of the target it does not cover.

This is the shape a `Look` stores: geometry is a spec, and a spec has to
say what the empty region contains, or two backends will disagree about it.

### Examples

```pycon
>>> r = reframe(Size(480, 850), Size(1280, 720))
>>> r.placement.offset, r.backdrop
((437, 0), Solid(rgb=(0, 0, 0)))
>>> reframe(Size(480, 850), Size(1280, 720), backdrop=Blurred()).backdrop
Blurred(sigma=15.0, dim=0.7)
```

### looks.geometry.SOCIAL_SIZES *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[int](https://docs.python.org/3/builtins/functions.html#int), [int](https://docs.python.org/3/builtins/functions.html#int)]]* *= {'shorts': (1080, 1920), 'square': (1080, 1080), 'story': (1080, 1920), 'tiktok': (1080, 1920), 'youtube': (1920, 1080)}*

Named target sizes. Kept because callers ask for “a YouTube Short”, not for
1080x1920 — but see [`social_size()`](_autosummary/looks.geometry.html.md#looks.geometry.social_size): these are a *convenience over*
[`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size), never a parallel vocabulary. Nothing in this module takes a
preset name; they resolve to a `Size` at the boundary.

### *class* looks.geometry.Size(width, height)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A pixel size. [`aspect`](_autosummary/looks.geometry.html.md#looks.geometry.Size.aspect) is width/height, never the other way round.

### Examples

```pycon
>>> Size(1920, 1080).aspect
1.7777777777777777
>>> Size(0, 10)
Traceback (most recent call last):
...
looks.geometry.GeometryError: a Size must be positive, got 0x10
```

#### *property* aspect *: [float](https://docs.python.org/3/builtins/functions.html#float)*

Width divided by height.

### *class* looks.geometry.Solid(rgb=(0, 0, 0))

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A flat colour behind the placed frame.

### Examples

```pycon
>>> Solid().rgb
(0, 0, 0)
```

### looks.geometry.center_box(inner, outer)

`inner` centred in `outer`, halving with the floor `mixing` used.

### Examples

```pycon
>>> center_box(Size(1439, 1080), Size(1920, 1080))
Box(x=240, y=0, width=1439, height=1080)
```

An odd leftover goes to the right/bottom, because the offset floors:

```pycon
>>> center_box(Size(3, 1), Size(4, 1))
Box(x=0, y=0, width=3, height=1)
```

* **Return type:**
  [`Box`](_autosummary/looks.geometry.html.md#looks.geometry.Box)

### looks.geometry.ffmpeg_chain(placement, `*`, backdrop=None)

The resolved `scale,crop,pad` chain for one placement.

**Resolved, not deferred.** ffmpeg can express fit and fill without knowing
the source size, via `scale=W:H:force_original_aspect_ratio=decrease`, and
that form is nearly identical — but *nearly* is the problem: it rounds where
this floors, so 1920x1080 into 1080x1920 differs by one row and the seam
goes black-to-white. More fundamentally, a placement that does not know its
source size cannot be inspected or diffed, which is the premise of the whole
package. Resolve against the clip, then emit.

Only a solid backdrop is emitted here; a [`Blurred`](_autosummary/looks.geometry.html.md#looks.geometry.Blurred) backdrop needs a
second copy of the input and therefore a two-branch graph, which is the
compiler’s business rather than this function’s.

### Examples

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720))
>>> ffmpeg_chain(p)
'scale=406:720,pad=1280:720:437:0:color=0x000000'
```

Filling crops instead of padding:

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720), mode="fill")
>>> ffmpeg_chain(p)
'scale=1280:2266,crop=1280:720:0:773'
```

A no-op placement emits a no-op chain, not an identity scale:

```pycon
>>> ffmpeg_chain(placement(Size(1280, 720), Size(1280, 720)))
''
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.geometry.placement(source, target, `*`, mode='fit', rounding='exact_floor')

The full geometric answer for one clip.

`fit` pads and never crops; `fill` crops and never pads; `stretch`
does neither.

### Examples

A portrait source into a landscape frame, fitted — padded left/right:

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720))
>>> p.scale, p.crop, p.offset
(Size(width=406, height=720), None, (437, 0))
```

The same pair, filled — cropped top/bottom, nothing padded:

```pycon
>>> p = placement(Size(480, 850), Size(1280, 720), mode="fill")
>>> p.scale, p.crop, p.offset
(Size(width=1280, height=2266), Box(x=0, y=773, width=1280, height=720), None)
```

Same size in and out: nothing happens at all.

```pycon
>>> p = placement(Size(1280, 720), Size(1280, 720))
>>> p.scale, p.crop, p.offset, p.resamples
(Size(width=1280, height=720), None, None, False)
```

* **Return type:**
  [`Placement`](_autosummary/looks.geometry.html.md#looks.geometry.Placement)

### looks.geometry.reframe(source, target, `*`, mode='fit', backdrop=None, rounding='exact_floor')

[`placement()`](_autosummary/looks.geometry.html.md#looks.geometry.placement) plus a backdrop.

* **Return type:**
  [`Reframe`](_autosummary/looks.geometry.html.md#looks.geometry.Reframe)

### looks.geometry.scaled_size(source, target, `*`, mode='fit', rounding='exact_floor')

The size the source is scaled to, before any crop or pad.

### Examples

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="fit")
Size(width=1080, height=607)
```

The rounding rule is visible right here, on an ordinary input — this is
the 607-versus-608 disagreement, not a contrived case:

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="fit",
...             rounding="exact_half_away")
Size(width=1080, height=608)
```

`fill` covers instead of fitting, so it goes the other way:

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="fill")
Size(width=3413, height=1920)
```

`stretch` is the target, by definition:

```pycon
>>> scaled_size(Size(1920, 1080), Size(1080, 1920), mode="stretch")
Size(width=1080, height=1920)
```

* **Return type:**
  [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)

### looks.geometry.snap_even(size)

Both axes rounded **down** to even — the yuv420p requirement.

H.264 in yuv420p subsamples chroma 2x2, so an odd dimension is not
encodable. Down rather than up, so the result never exceeds a target the
caller asked for.

### Examples

```pycon
>>> snap_even(Size(1439, 1081))
Size(width=1438, height=1080)
>>> snap_even(Size(1920, 1080))
Size(width=1920, height=1080)
```

* **Return type:**
  [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)

### looks.geometry.social_size(name)

Resolve a [`SOCIAL_SIZES`](_autosummary/looks.geometry.html.md#looks.geometry.SOCIAL_SIZES) preset name.

A convenience over [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size), never a parallel vocabulary — nothing else
in this module accepts a preset name, so a preset cannot acquire behaviour
of its own.

### Examples

```pycon
>>> social_size('shorts')
Size(width=1080, height=1920)
>>> social_size('myspace')
Traceback (most recent call last):
...
looks.geometry.GeometryError: unknown size preset 'myspace'; known: ...
```

* **Return type:**
  [`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)


# _autosummary/looks.licence.html.md

# looks.licence

What an implementation costs you in obligations, and when to refuse it.

This is the module the package exists for. Everything else in `looks`
computes a filter string; this decides whether you are allowed to run it.

**looks reports observations, not legal conclusions.**

A tier is not a legal determination. It is a position on a policy ladder this
project chose, derived from things that were mechanically observed on a stated
date — a command that was run, a file that was read, a binary that was
interrogated — and every row records that observation so you can check the
derivation rather than trust the label.

looks refuses when it cannot observe. It does not adjudicate: where an
artifact’s own statements about itself disagree, looks reports the
disagreement and refuses, and does not decide which statement is true.

Raising a ceiling is a decision about *your* obligations, not about this
software’s. Whether the licences and terms recorded here permit what you
intend to do is a question for you and your counsel.

## The shape

**The facts are four orthogonal axes** — [`Coupling`](_autosummary/looks.licence.html.md#looks.licence.Coupling), [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach),
[`Conveyance`](_autosummary/looks.licence.html.md#looks.licence.Conveyance), [`FieldOfUse`](_autosummary/looks.licence.html.md#looks.licence.FieldOfUse) — recorded on [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms), which an
implementation declares about itself. \*An implementation declares terms, never
a tier.\* A frozen `tier=` field would be wrong twice over: it is a false
refusal for the LGPL-clean majority of ffmpeg’s colour vocabulary, and it
cannot distinguish the one filter (`eq`) that genuinely is GPL-only. The
same effect is `Tier.WEAK_COPYLEFT` on an LGPL ffmpeg and
`Tier.COPYLEFT_TOOL` on a GPL one, so the tier is *resolved* at compile
time by [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify), from what the implementation declared joined with
what the environment turned out to be.

**The ladder is a replaceable policy projection of three of those axes**, not a
fact about licences — which is why the function that computes it is called
[`project_onto_ladder()`](_autosummary/looks.licence.html.md#looks.licence.project_onto_ladder) and the shipped ordering is
[`DFLT_LADDER`](_autosummary/looks.licence.html.md#looks.licence.DFLT_LADDER), a default on [`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy) rather than a constant of
the domain. Rungs 2 and 3 are *not* ordered by obligation-inclusion: in-process
LGPL and subprocess GPL impose different duties, not more and fewer, and plenty
of corporate policies rank them the other way. The shipped order is chosen for
what this federation ships — Python source that shells out and bundles nothing.
A caller with a different posture passes `Policy(order=...)`.

\*\*Three regions are off the ladder, where no `max_tier` reaches them.\*\*
`Verdict.FORBIDDEN` (in-process strong copyleft, plus any recorded
prohibition), `Verdict.FIELD_RESTRICTED` (non-commercial, research-only)
and `Verdict.UNKNOWN`. Field of use is *not commensurable* with copyleft
strength — a non-commercial model is not “more copyleft than GPL”, it is a
different kind of failure — so a ladder that admits it when you raise the
ceiling one notch is a trap, and so is a rung you can opt into for something
the design says to “always refuse”.

**\`\`max_tier\`\` is not the commercial-safe knob.** Every rung, including
`Tier.COPYLEFT_SHIPPED`, is commercially usable — a source offer is a
duty, not a prohibition. What is *not* commercially usable is
`FieldOfUse.NON_COMMERCIAL`, which is off the ladder. So
“commercial-safe only” is `allow_field_restricted=frozenset()`, which is
already the default. Advertise it as `max_tier` and the promise and the
semantics drift apart on day one.

## What this module does not restate

Two questions belong to [`looks.environment`](_autosummary/looks.environment.html.md#module-looks.environment) and are consumed from it
rather than duplicated here: *which ffmpeg filters are GPL-gated*
(`needs_gpl`, over the committed `ffmpeg_gates.json`) and \*what licence
does this binary carry\* (`probe` -> `FfmpegEnv.licence`, from `ffmpeg
-L`). A second copy of either is how two detectors start disagreeing.
[`ffmpeg_terms()`](_autosummary/looks.licence.html.md#looks.licence.ffmpeg_terms) and [`assess_ffmpeg_chain()`](_autosummary/looks.licence.html.md#looks.licence.assess_ffmpeg_chain) are the joins.

```pycon
>>> env = FfmpegEnv(path='/opt/homebrew/bin/ffmpeg', licence=Licence.GPL3,
...                 filters=frozenset({'lut3d', 'lutrgb', 'eq'}))
>>> classify(ffmpeg_terms(env)).tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

### Module Attributes

| [`STALE_AFTER_DAYS`](_autosummary/looks.licence.html.md#looks.licence.STALE_AFTER_DAYS)           | Days after which a ledger row's evidence is *reported* stale.                                                                                                                                              |
|-----------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`LEDGER_PATH`](_autosummary/looks.licence.html.md#looks.licence.LEDGER_PATH)                | The evidence ledger, one row per `(provider, realisation, component)`.                                                                                                                                     |
| [`LEDGER_SCHEMA`](_autosummary/looks.licence.html.md#looks.licence.LEDGER_SCHEMA)              | Its schema tag.                                                                                                                                                                                            |
| [`SEE_DISCLAIMER`](_autosummary/looks.licence.html.md#looks.licence.SEE_DISCLAIMER)             | The one-line pointer a refusal carries.                                                                                                                                                                    |
| [`RESTRICTED_FIELDS`](_autosummary/looks.licence.html.md#looks.licence.RESTRICTED_FIELDS)          | The field-of-use values that are a restriction rather than an absence of one.                                                                                                                              |
| [`STRONG_COPYLEFT`](_autosummary/looks.licence.html.md#looks.licence.STRONG_COPYLEFT)            | The reaches that put an in-process implementation in the forbidden region.                                                                                                                                 |
| [`LICENCE_VOCABULARY_PATH`](_autosummary/looks.licence.html.md#looks.licence.LICENCE_VOCABULARY_PATH)    | the SSOT for every SPDX name looks accepts, so a package that records licences (falaw's terms ledger) imports the names instead of keeping its own list.                                                   |
| [`SPDX_LICENSE_LIST_VERSION`](_autosummary/looks.licence.html.md#looks.licence.SPDX_LICENSE_LIST_VERSION)  | The SPDX License List release [`REACH_BY_SPDX`](_autosummary/looks.licence.html.md#looks.licence.REACH_BY_SPDX) is written against.                                                                                           |
| [`REACH_BY_SPDX`](_autosummary/looks.licence.html.md#looks.licence.REACH_BY_SPDX)              | SPDX identifier -> copyleft [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach).                                                                                                                        |
| [`EXCLUDED_SPDX`](_autosummary/looks.licence.html.md#looks.licence.EXCLUDED_SPDX)              | Identifiers left out of [`REACH_BY_SPDX`](_autosummary/looks.licence.html.md#looks.licence.REACH_BY_SPDX) on purpose, with the reason.                                                                                        |
| [`SPDX_IDS`](_autosummary/looks.licence.html.md#looks.licence.SPDX_IDS)                   | Every SPDX identifier the vocabulary accepts by name (with or without a reach).                                                                                                                            |
| [`LICENSE_REF`](_autosummary/looks.licence.html.md#looks.licence.LICENSE_REF)                | any `LicenseRef-*` is a valid name.                                                                                                                                                                        |
| [`UNKNOWN_LICENCE`](_autosummary/looks.licence.html.md#looks.licence.UNKNOWN_LICENCE)            | A ledger's spelling for "nobody has read the terms yet".                                                                                                                                                   |
| [`DFLT_LADDER`](_autosummary/looks.licence.html.md#looks.licence.DFLT_LADDER)                | The shipped ladder, lowest rung first — a **default on** [`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy), not a constant of the domain.                                                            |
| [`DFLT_MAX_TIER`](_autosummary/looks.licence.html.md#looks.licence.DFLT_MAX_TIER)              | "Shelling out to a copyleft binary is fine", stated precisely.                                                                                                                                             |
| [`DFLT_POLICY`](_autosummary/looks.licence.html.md#looks.licence.DFLT_POLICY)                | shell out to a copyleft binary freely, convey nothing, and accept no field-of-use restriction.                                                                                                             |
| [`SPDX_BY_FFMPEG_LICENCE`](_autosummary/looks.licence.html.md#looks.licence.SPDX_BY_FFMPEG_LICENCE)     | What `ffmpeg -L` reports, as an SPDX identifier.                                                                                                                                                           |
| [`NONFREE_PROHIBITION`](_autosummary/looks.licence.html.md#looks.licence.NONFREE_PROHIBITION)        | The nonfree refusal, recorded as a prohibition so it is checked **before** any ceiling comparison and cannot be folded into UNKNOWN — whose remedy text is "supply evidence", which is exactly wrong here. |
| [`KNOWN_COMPONENTS`](_autosummary/looks.licence.html.md#looks.licence.KNOWN_COMPONENTS)           | The component vocabulary the ledger is validated against.                                                                                                                                                  |
| [`KNOWN_REALISATION_PREFIXES`](_autosummary/looks.licence.html.md#looks.licence.KNOWN_REALISATION_PREFIXES) | How a row may say where the thing came from.                                                                                                                                                               |

### Functions

| [`reach_of`](_autosummary/looks.licence.html.md#looks.licence.reach_of)(spdx)                                | Map one SPDX identifier onto a [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach).                                  |
|------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------|
| [`is_valid_licence`](_autosummary/looks.licence.html.md#looks.licence.is_valid_licence)(expression, \*[, known])     | Whether *expression* is `unknown`, or names from *known* / `LicenseRef-*` joined by `AND` / `OR` (parentheses ignored). |
| [`validate_licence`](_autosummary/looks.licence.html.md#looks.licence.validate_licence)(expression, \*[, known])     | *expression* itself, or `ValueError` saying how to spell it.                                                            |
| [`project_onto_ladder`](_autosummary/looks.licence.html.md#looks.licence.project_onto_ladder)(terms)                    | Project three axes onto a rung.                                                                                         |
| [`classify`](_autosummary/looks.licence.html.md#looks.licence.classify)(terms, \*[, today])                  | Locate `terms` in the axis space.                                                                                       |
| [`assess`](_autosummary/looks.licence.html.md#looks.licence.assess)(terms, \*[, order, today])             | Assess a provider made of several components: **the worst one wins.**                                                   |
| [`check`](_autosummary/looks.licence.html.md#looks.licence.check)(assessment, policy, subject, \*[, ...]) | Raise unless `policy` admits `assessment`.                                                                              |
| [`ffmpeg_terms`](_autosummary/looks.licence.html.md#looks.licence.ffmpeg_terms)(env, \*[, realisation, today])   | One probed ffmpeg binary, as [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms).                                    |
| [`assess_ffmpeg_chain`](_autosummary/looks.licence.html.md#looks.licence.assess_ffmpeg_chain)(filters, \*, env[, ...])  | The licence position of a filter chain on one probed binary.                                                            |
| [`ledger`](_autosummary/looks.licence.html.md#looks.licence.ledger)()                                      | The evidence ledger: what was observed, about whom, and when.                                                           |
| [`terms_for`](_autosummary/looks.licence.html.md#looks.licence.terms_for)(provider[, realisation, component]) | Every ledger row matching a provider, optionally narrowed.                                                              |
| [`unverified_claims`](_autosummary/looks.licence.html.md#looks.licence.unverified_claims)()                           | What the research explicitly did **not** establish.                                                                     |

### Classes

| [`Coupling`](_autosummary/looks.licence.html.md#looks.licence.Coupling)(\*values)                                 | How the implementation is reached — whether copyleft can touch us.                    |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------|
| [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach)(\*values)                                    | How far the implementation's copyleft extends.                                        |
| [`Conveyance`](_autosummary/looks.licence.html.md#looks.licence.Conveyance)(\*values)                               | Whether a *declared dependency closure* ships the implementation.                     |
| [`FieldOfUse`](_autosummary/looks.licence.html.md#looks.licence.FieldOfUse)(\*values)                               | Whether the *purpose* is permitted.                                                   |
| [`Tier`](_autosummary/looks.licence.html.md#looks.licence.Tier)(\*values)                                     | A rung on a ladder that is **policy, not fact**.                                      |
| [`Verdict`](_autosummary/looks.licence.html.md#looks.licence.Verdict)(\*values)                                  | Which region of the axis space the terms landed in.                                   |
| [`Patent`](_autosummary/looks.licence.html.md#looks.licence.Patent)(\*, patent_id, jurisdiction[, holder, ...]) | A patent encumbrance, which no copyright vocabulary can express.                      |
| [`Evidence`](_autosummary/looks.licence.html.md#looks.licence.Evidence)(\*, method, observed, observed_on[, ...]) | One observation, with enough context to be re-checked or disbelieved.                 |
| [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms)(\*, provider, realisation, spdx, coupling)   | What one component declares about itself.                                             |
| [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)(\*, terms, tier, verdict[, ...])        | Where [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify) located some terms. |
| [`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)(\*[, max_tier, ...])                        | A ceiling, plus the thing a ceiling deliberately cannot reach.                        |

### Exceptions

| [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)      | Base for every licence refusal.                     |
|-------------------------------------------------------------------------|-----------------------------------------------------|
| [`LicenceCeilingExceeded`](_autosummary/looks.licence.html.md#looks.licence.LicenceCeilingExceeded) | On the ladder, above the ceiling.                   |
| [`LicenceForbidden`](_autosummary/looks.licence.html.md#looks.licence.LicenceForbidden)       | Off the ladder, permanently.                        |
| [`LicenceFieldRestricted`](_autosummary/looks.licence.html.md#looks.licence.LicenceFieldRestricted) | Non-commercial / research-only / no-derivatives.    |
| [`LicenceUnknown`](_autosummary/looks.licence.html.md#looks.licence.LicenceUnknown)         | Undeterminable, unprobeable, or self-contradictory. |

### *class* looks.licence.Assessment(`*`, terms, tier, verdict, reasons=(), advisories=(), parts=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Where [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify) located some terms. Not a permission.

`tier is None` means *no rung* — either an axis is unknown or the terms
are in the forbidden region. A `Verdict.FIELD_RESTRICTED` assessment
**still carries its rung**, and that is the fix for a real defect: with the
rung dropped, honouring a field-of-use opt-in left nothing for the ceiling
test to compare, so opting into a research model silently waived the
copyleft ceiling as well.

#### advisories *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

live patents,
recorded conditions, stale evidence, an explicit reach override.

* **Type:**
  Things a caller must be told but which are not refusals

#### parts *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Assessment](_autosummary/looks.licence.html.md#looks.licence.Assessment), ...]*

The per-component assessments when this came from [`assess()`](_autosummary/looks.licence.html.md#looks.licence.assess).
[`check()`](_autosummary/looks.licence.html.md#looks.licence.check) applies the ceiling to **every** part, so a composite
cannot admit something one of its components would not.

#### *property* severity *: [int](https://docs.python.org/3/builtins/functions.html#int)*

Rank in `_VERDICT_SEVERITY`; higher is louder.

### *class* looks.licence.Conveyance(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Whether a *declared dependency closure* ships the implementation.

Whose closure is the load-bearing word. A caller’s pre-existing
`imageio-ffmpeg` is `FINDS` — `looks` does not declare it and
does not convey it. It becomes `CONVEYS` for whoever *does* declare
it, which is why a ledger row is keyed on how you obtain the thing rather
than on the thing: `realisation="system"` finds, `realisation="pypi:x"`
describes the position of a package that declares `x`.

### *class* looks.licence.Coupling(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

How the implementation is reached — whether copyleft can touch us.

This axis and [`Conveyance`](_autosummary/looks.licence.html.md#looks.licence.Conveyance) are the two that separate the four cases
people habitually conflate: executing a copyleft program you found
(`SUBPROCESS` + `FINDS`), executing one you shipped (`+ CONVEYS`),
linking one (`IN_PROCESS`), and calling a hosted one (`SERVICE`).

### looks.licence.DFLT_LADDER *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Tier](_autosummary/looks.licence.html.md#looks.licence.Tier), ...]* *= (Tier.PURE, Tier.PERMISSIVE, Tier.WEAK_COPYLEFT, Tier.COPYLEFT_TOOL, Tier.COPYLEFT_SHIPPED)*

The shipped ladder, lowest rung first — a **default on** [`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy),
not a constant of the domain. Chosen for what this federation ships: Python
source that shells out and bundles nothing, where the question that matters
is “does copyleft touch our source” and rung 3 answers “no, unless you later
ship the tool”. Pass your own to reorder it.

### looks.licence.DFLT_MAX_TIER *= Tier.COPYLEFT_TOOL*

“Shelling out to a copyleft binary is fine”, stated precisely.

### looks.licence.DFLT_POLICY *= Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>))*

shell out to a copyleft binary freely, convey nothing,
and accept no field-of-use restriction.

* **Type:**
  The shipped ceiling

### looks.licence.EXCLUDED_SPDX *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= mappingproxy({'BSD-4-Clause': 'the advertising clause is a real obligation, and the text is word-for-word BSD-3-Clause plus one paragraph, so it must be excluded explicitly or it gets waved through as BSD'})*

Identifiers left out of [`REACH_BY_SPDX`](_autosummary/looks.licence.html.md#looks.licence.REACH_BY_SPDX) on purpose, with the reason.
Recorded rather than merely omitted, because an absence looks identical to
an oversight and someone eventually “fixes” it.

### *class* looks.licence.Evidence(`*`, method, observed, observed_on, command=None, source_url=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One observation, with enough context to be re-checked or disbelieved.

#### is_stale(`*`, today=None)

Older than [`STALE_AFTER_DAYS`](_autosummary/looks.licence.html.md#looks.licence.STALE_AFTER_DAYS). Reported, never auto-refused.

### Examples

```pycon
>>> old = Evidence(method="read", observed="x",
...                observed_on="2020-01-01")
>>> old.is_stale(today=date(2026, 9, 2))
True
>>> Evidence(method="read", observed="x", observed_on="2026-09-02"
...          ).is_stale(today=date(2026, 9, 2))
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### *class* looks.licence.FieldOfUse(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Whether the *purpose* is permitted. Orthogonal to every axis above.

No SPDX identifier carries this, so it is always a declared column and is
never parsed out of a licence id: `CC-BY-NC-SA-4.0` is a listed
identifier whose non-commercial character is not derivable from the string,
and AnimeGANv2’s terms have no identifier at all.

### looks.licence.KNOWN_COMPONENTS *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= frozenset({'assets', 'binary', 'bundled-ffmpeg', 'code', 'model', 'transitive', 'weights'})*

The component vocabulary the ledger is validated against. Closed on purpose:
`code` and `weights` being separate rows is what keeps a permissively
licensed port of non-permissive weights from reading as permissive.

### looks.licence.KNOWN_REALISATION_PREFIXES *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]* *= ('system', 'self', 'any', 'pypi:', 'github:', 'weights:', 'hosted:', 'commercial:')*

How a row may say where the thing came from. `@` separates a platform,
because a wheel’s tier is a property of the wheel: one distribution name
covers three different answers across macOS arm64, macOS x86_64 and
manylinux.

### looks.licence.LEDGER_PATH *= PosixPath('/home/runner/work/looks/looks/looks/data/provider_terms.json')*

The evidence ledger, one row per `(provider, realisation, component)`.

### looks.licence.LEDGER_SCHEMA *= 'looks.provider_terms/v1'*

Its schema tag. An unrecognised tag is refused loudly.

### looks.licence.LICENCE_VOCABULARY_PATH *= PosixPath('/home/runner/work/looks/looks/looks/data/licence_vocabulary.json')*

the
SSOT for every SPDX name looks accepts, so a package that records licences
(falaw’s terms ledger) imports the names instead of keeping its own list.

* **Type:**
  The licence vocabulary, as data (`looks/data/licence_vocabulary.json`)

### looks.licence.LICENSE_REF *= re.compile('LicenseRef-[A-Za-z0-9.\\\\-]+')*

any `LicenseRef-*` is a valid name.

* **Type:**
  SPDX’s own convention for bespoke terms

### *exception* looks.licence.LicenceCeilingExceeded

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

On the ladder, above the ceiling. Raise it, or pick a lower provider.

### *exception* looks.licence.LicenceFieldRestricted

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

Non-commercial / research-only / no-derivatives. Its OWN opt-in.

### *exception* looks.licence.LicenceForbidden

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

Off the ladder, permanently. There is no opt-in and no ceiling.

### *exception* looks.licence.LicenceUnknown

Bases: [`LooksLicenceError`](_autosummary/looks.licence.html.md#looks.licence.LooksLicenceError)

Undeterminable, unprobeable, or self-contradictory. Unknown refuses.

### *exception* looks.licence.LooksLicenceError

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

Base for every licence refusal.

### looks.licence.NONFREE_PROHIBITION *= "FFmpeg calls this build nonfree and unredistributable. That is the project's own characterisation of it, not an inference, and no evidence lifts it. The incremental capability is nil for this package in any case: libfdk_aac and libmpeghdec are audio, decklink is capture hardware, and the libnpp filters have LGPL equivalents in unsharp and convolution."*

The nonfree refusal, recorded as a prohibition so it is checked **before**
any ceiling comparison and cannot be folded into UNKNOWN — whose remedy text
is “supply evidence”, which is exactly wrong here. FFmpeg’s own words for
such a build are “nonfree and unredistributable”, which is the
best-characterised refusal available and one no evidence can lift.

### *class* looks.licence.Patent(`*`, patent_id, jurisdiction, holder='', status='unknown', expiry=None, source_url=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A patent encumbrance, which no copyright vocabulary can express.

Forced into existence by one row: Ebsynth is *public-domain code*
implementing Adobe’s PatchMatch (US8861869B2, Active, anticipated expiry
2030-08-16). Public domain is the most permissive value any copyright
vocabulary has, and for that artifact it is the wrong answer.

`looks` **records a patent and reports it; it never refuses on it.** A
patent binds an act in a jurisdiction rather than a redistribution, and
deciding whether it binds *your* act is the adjudication the honesty rule
forbids. What it may not do is be invisible — see
[`Assessment.advisories`](_autosummary/looks.licence.html.md#looks.licence.Assessment.advisories).

#### is_live(`*`, today=None)

Whether it is still, or might still be, in force.

Unknown expiry counts as live. Unknown is not permission here either.

### Examples

```pycon
>>> ebsynth = Patent(patent_id="US8861869B2", jurisdiction="US",
...                  status="active", expiry="2030-08-16")
>>> ebsynth.is_live(today=date(2026, 9, 2))
True
>>> ebsynth.is_live(today=date(2031, 1, 1))
False
>>> Patent(patent_id="?", jurisdiction="US").is_live()
True
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### *class* looks.licence.Policy(`*`, max_tier=Tier.COPYLEFT_TOOL, allow_field_restricted=frozenset({}), order=(Tier.PURE, Tier.PERMISSIVE, Tier.WEAK_COPYLEFT, Tier.COPYLEFT_TOOL, Tier.COPYLEFT_SHIPPED))

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A ceiling, plus the thing a ceiling deliberately cannot reach.

**\`\`max_tier\`\` is not the commercial-safe knob**, and saying so once here
is cheaper than the drift: every rung is commercially usable, so what
“commercial-safe only” means is `allow_field_restricted=frozenset()` —
already the default.

### Examples

```pycon
>>> Policy().max_tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
>>> Policy().admits(Tier.COPYLEFT_TOOL)
True
>>> Policy(max_tier=Tier.WEAK_COPYLEFT).admits(Tier.COPYLEFT_TOOL)
False
```

Off the ladder is off the ladder — no ceiling admits it:

```pycon
>>> Policy(max_tier=Tier.COPYLEFT_SHIPPED).admits(None)
False
```

#### admits(tier)

Whether the ceiling reaches `tier`. `None` is never admitted.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### allow_field_restricted *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[FieldOfUse](_autosummary/looks.licence.html.md#looks.licence.FieldOfUse)]*

Which field-of-use restrictions the caller has deliberately accepted.
Empty by default, and **never** widened by `max_tier`.

#### rank(tier)

Position on *this* policy’s ladder.

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### looks.licence.REACH_BY_SPDX *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Reach](_autosummary/looks.licence.html.md#looks.licence.Reach)]* *= mappingproxy({'MIT': <Reach.NONE: 'none'>, 'MIT-0': <Reach.NONE: 'none'>, 'BSD-2-Clause': <Reach.NONE: 'none'>, 'BSD-3-Clause': <Reach.NONE: 'none'>, '0BSD': <Reach.NONE: 'none'>, 'ISC': <Reach.NONE: 'none'>, 'Apache-2.0': <Reach.NONE: 'none'>, 'CC0-1.0': <Reach.NONE: 'none'>, 'Unlicense': <Reach.NONE: 'none'>, 'BlueOak-1.0.0': <Reach.NONE: 'none'>, 'Python-2.0': <Reach.NONE: 'none'>, 'MPL-2.0': <Reach.FILE: 'file'>, 'EPL-2.0': <Reach.FILE: 'file'>, 'CDDL-1.0': <Reach.FILE: 'file'>, 'LGPL-2.1-only': <Reach.LIBRARY: 'library'>, 'LGPL-2.1-or-later': <Reach.LIBRARY: 'library'>, 'LGPL-3.0-only': <Reach.LIBRARY: 'library'>, 'LGPL-3.0-or-later': <Reach.LIBRARY: 'library'>, 'GPL-2.0-only': <Reach.PROGRAM: 'program'>, 'GPL-2.0-or-later': <Reach.PROGRAM: 'program'>, 'GPL-3.0-only': <Reach.PROGRAM: 'program'>, 'GPL-3.0-or-later': <Reach.PROGRAM: 'program'>, 'SSPL-1.0': <Reach.PROGRAM: 'program'>, 'AGPL-3.0-only': <Reach.NETWORK: 'network'>, 'AGPL-3.0-or-later': <Reach.NETWORK: 'network'>})*

SPDX identifier -> copyleft [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach). SPDX is the vocabulary; the axes
are ours, because SPDX encodes none of them — it cannot say whether you
linked or executed, whether you shipped or found, or whether the field of
use is restricted. Anything unlisted is `Reach.UNKNOWN`, which
refuses, in both directions. Widening this table is a dated decision, never
a convenience. Data: `looks/data/licence_vocabulary.json`.

### looks.licence.RESTRICTED_FIELDS *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[FieldOfUse](_autosummary/looks.licence.html.md#looks.licence.FieldOfUse)]* *= frozenset({FieldOfUse.NON_COMMERCIAL, FieldOfUse.NO_DERIVATIVES, FieldOfUse.RESEARCH_ONLY})*

The field-of-use values that are a restriction rather than an absence of
one. `FieldOfUse.UNKNOWN` is deliberately absent: “we do not know what
this restricts” is an unknown, and folding it in here would let a caller opt
into it, which is laundering unknown into permission.

### *class* looks.licence.Reach(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

How far the implementation’s copyleft extends.

### looks.licence.SEE_DISCLAIMER *= 'looks reports observations, not legal conclusions — see looks.licence.DISCLAIMER.'*

The one-line pointer a refusal carries. The full `DISCLAIMER` on every
raise becomes noise, and noise is how a disclaimer stops being read.

### looks.licence.SPDX_BY_FFMPEG_LICENCE *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[Licence](_autosummary/looks.environment.html.md#looks.environment.Licence), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= {Licence.GPL2: 'GPL-2.0-or-later', Licence.GPL3: 'GPL-3.0-or-later', Licence.LGPL21: 'LGPL-2.1-or-later', Licence.LGPL3: 'LGPL-3.0-or-later'}*

What `ffmpeg -L` reports, as an SPDX identifier. “or-later” throughout,
because FFmpeg’s own cascade says “version N, or (at your option) any later
version”. `Licence.NONFREE` and `Licence.UNKNOWN` are absent on
purpose: neither is a licence position, and each refuses differently.

### looks.licence.SPDX_IDS *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= frozenset({'0BSD', 'AGPL-3.0-only', 'AGPL-3.0-or-later', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'BlueOak-1.0.0', 'CC-BY-4.0', 'CC-BY-NC-4.0', 'CC-BY-NC-SA-4.0', 'CC-BY-SA-4.0', 'CC0-1.0', 'CDDL-1.0', 'EPL-2.0', 'GPL-2.0-only', 'GPL-2.0-or-later', 'GPL-3.0-only', 'GPL-3.0-or-later', 'ISC', 'LGPL-2.1-only', 'LGPL-2.1-or-later', 'LGPL-3.0-only', 'LGPL-3.0-or-later', 'MIT', 'MIT-0', 'MPL-2.0', 'Python-2.0', 'SSPL-1.0', 'Unlicense', 'WTFPL'})*

Every SPDX identifier the vocabulary accepts by name (with or without a reach).

### looks.licence.SPDX_LICENSE_LIST_VERSION *= '3.28.0'*

The SPDX License List release [`REACH_BY_SPDX`](_autosummary/looks.licence.html.md#looks.licence.REACH_BY_SPDX) is written against.
Recorded because the mapping is only as current as the list it was read
from, and a widened row is a dated decision.

### looks.licence.STALE_AFTER_DAYS *= 365*

Days after which a ledger row’s evidence is *reported* stale. Deliberately
never an automatic refusal: staleness is not a licence fact, refusing on it
would stop the package working offline for a non-licence reason, and a
refusal nobody can act on is the one people delete.

### looks.licence.STRONG_COPYLEFT *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[Reach](_autosummary/looks.licence.html.md#looks.licence.Reach)]* *= frozenset({Reach.NETWORK, Reach.PROGRAM})*

The reaches that put an in-process implementation in the forbidden region.

### *class* looks.licence.Terms(`*`, provider, realisation, spdx, coupling, component='code', conveyance=Conveyance.UNKNOWN, field_of_use=FieldOfUse.UNKNOWN, reach=None, patents=(), conditions=(), prohibition=None, contradiction=None, verified=True, evidence=(), note='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What one component declares about itself. **Terms, never a tier.**

Keyed on `(provider, realisation, component)`. `realisation` is \*how
you obtain it\* — `"system"` found on PATH, `"pypi:<dist>"` conveyed by
a distribution, `"weights:<repo>"`, `"hosted:<name>"` — because that is
what makes `Conveyance.CONVEYS` expressible at all: one row per way
of getting a thing, not one row per thing. `component` is what separates
a package’s own code from the binary in its wheel, and a model’s code from
its weights: `animegan2-pytorch` is MIT code over weights with no licence
at all, and a metadata scan gets that exactly backwards.

Every default that could be a guess refuses instead: an undeclared
`conveyance` or `field_of_use` is `UNKNOWN`.

#### conditions *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

Conditions carried as data rather than adjudicated — a revenue
threshold, a share-alike duty, a hardware floor.

#### contradiction *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

The artifact’s own statements disagree. Refuses as UNKNOWN — looks
reports the disagreement and does not decide which statement is true.

#### *property* key *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

`(provider, realisation, component)`.

#### prohibition *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

the terms grant this use to nobody
(FFmpeg’s “nonfree and unredistributable”), or to nobody here (a
territorial exclusion). Not a rung and not a field-of-use opt-in.

* **Type:**
  A recorded, unliftable prohibition

#### reach *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[Reach](_autosummary/looks.licence.html.md#looks.licence.Reach)]*

Override the [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach) derived from `spdx`. Requires a
`note`, because an unexplained override silently makes a row the
most permissive of its available readings — which is how a compound
`"Apache-2.0 AND GPL-3.0-or-later"` row once classified PERMISSIVE.

#### *property* resolved_reach *: [Reach](_autosummary/looks.licence.html.md#looks.licence.Reach)*

The declared reach, or the one [`reach_of()`](_autosummary/looks.licence.html.md#looks.licence.reach_of) derives.

### Examples

```pycon
>>> t = Terms(provider="p", realisation="system",
...           spdx="GPL-2.0-or-later", coupling=Coupling.SUBPROCESS)
>>> t.resolved_reach
<Reach.PROGRAM: 'program'>
```

#### verified *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

`False` refuses as UNKNOWN. A row that is recorded but not established
is not a fact, and “do not cite as fact” has to be executable to hold.

### *class* looks.licence.Tier(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

A rung on a ladder that is **policy, not fact**.

Deliberately a plain [`enum.Enum`](https://docs.python.org/3/library/enum.html#enum.Enum) with no ordering of its own, so
`<` cannot silently mean the shipped ladder when a caller supplied a
different one. Ranking goes through [`Policy.rank()`](_autosummary/looks.licence.html.md#looks.licence.Policy.rank).

|   rung | tier               | obligation                                                                        |
|--------|--------------------|-----------------------------------------------------------------------------------|
|      0 | `PURE`             | none — nothing external is reached                                                |
|      1 | `PERMISSIVE`       | notice retention on conveyance                                                    |
|      2 | `WEAK_COPYLEFT`    | notice + relink; dynamic linkage only                                             |
|      3 | `COPYLEFT_TOOL`    | none on your code; a prohibition on a *future*<br/>act, namely conveying the tool |
|      4 | `COPYLEFT_SHIPPED` | full source-offer duty, inherited downstream                                      |

Rungs 3 and 4 are ordered by obligation-inclusion, unambiguously. Rungs 2
and 3 are **not**: in-process LGPL and subprocess GPL impose different
duties, not more and fewer.

### looks.licence.UNKNOWN_LICENCE *= 'unknown'*

A ledger’s spelling for “nobody has read the terms yet”.

### *class* looks.licence.Verdict(\*values)

Bases: [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Which region of the axis space the terms landed in.

`ON_LADDER` is **not** “admitted”. [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify) locates terms; it
does not apply a ceiling, and reading `ON_LADDER` as permission is the
false-permission direction. [`check()`](_autosummary/looks.licence.html.md#looks.licence.check) is what admits or refuses.

The other three are the regions no `max_tier` reaches, kept apart because
their remedies genuinely differ: raise the ceiling, no opt-in exists, a
separate opt-in, supply evidence.

### looks.licence.assess(terms, `*`, order=(Tier.PURE, Tier.PERMISSIVE, Tier.WEAK_COPYLEFT, Tier.COPYLEFT_TOOL, Tier.COPYLEFT_SHIPPED), today=None)

Assess a provider made of several components: **the worst one wins.**

Deliberately *not* a per-axis join. Join OpenCV’s Apache-2.0 in-process C++
with the GPL ffmpeg conveyed in the same wheel and you get “we link a GPL
program in-process” — a chimera true of neither component, which then
classifies FORBIDDEN. Each component keeps its own row, the caller sees
which half is the problem, and [`check()`](_autosummary/looks.licence.html.md#looks.licence.check) applies the ceiling to \*\*every
part\*\*, so `order` only decides which component gets named first.

### Examples

```pycon
>>> code = Terms(provider="moviepy", realisation="pypi:moviepy",
...              spdx="MIT", coupling=Coupling.IN_PROCESS,
...              conveyance=Conveyance.CONVEYS,
...              field_of_use=FieldOfUse.UNRESTRICTED)
>>> shipped = Terms(provider="moviepy", realisation="pypi:moviepy",
...                 component="transitive", spdx="GPL-2.0-or-later",
...                 coupling=Coupling.SUBPROCESS,
...                 conveyance=Conveyance.CONVEYS,
...                 field_of_use=FieldOfUse.UNRESTRICTED)
>>> classify(code).tier
<Tier.PERMISSIVE: 'permissive'>
>>> assess([code, shipped]).tier
<Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>
>>> len(assess([code, shipped]).parts)
2
```

* **Return type:**
  [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)

### looks.licence.assess_ffmpeg_chain(filters, `*`, env, realisation='system', today=None)

The licence position of a filter chain on one probed binary.

Joins the two things [`looks.environment`](_autosummary/looks.environment.html.md#module-looks.environment) already answers — what the
binary’s `-L` says, and which filters FFmpeg gates behind
`--enable-gpl` — without restating either.

Three rules, in the order they bite:

1. **A nonfree build is refused first**, before any ceiling comparison.
2. \*\*A GPL-gated filter does not raise the tier; the binary already has
   it.\*\* Every filter in a GPL build is reached through a GPL program, so
   the chain’s position is the *binary’s* rung. What the gated filters
   change is the *reason*, which the refusal message needs: an `eq` look
   does not merely cost more obligations, it does not exist on an LGPL
   build at all.
3. **A disagreement between the two authorities refuses.** A binary whose
   `-L` says LGPL while it carries filters FFmpeg gates behind
   `--enable-gpl` is contradicting itself, exactly as `av` does, and
   `looks` reports the disagreement rather than picking a side.

Availability is reported, never refused here: a filter absent from the
declared environment is a compile-time refusal (it is the *stronger* check,
catching `--disable-filter=eq` on a GPL build, which no tier table can),
and that refusal belongs to the compiler. It arrives as an advisory.

* **Raises:**
  [**UnknownFilter**](_autosummary/looks.environment.html.md#looks.environment.UnknownFilter) – A name that is not an ffmpeg filter.
      Deliberately not swallowed: this function reports a name carrying
      no gate as GPL-free, so an unrecognised one would be a *computed*
      false permission at the licence tier’s entry point.
* **Return type:**
  [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)

### Examples

```pycon
>>> gpl = FfmpegEnv(path='/opt/homebrew/bin/ffmpeg',
...                 licence=Licence.GPL3,
...                 filters=frozenset({'lut3d', 'lutrgb', 'eq'}))
>>> a = assess_ffmpeg_chain(['lut3d', 'lutrgb'], env=gpl)
>>> a.tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

The Que Calor chain is LGPL-clean, so the same chain on an LGPL build
is two rungs lower — and the grade filter everyone reaches for is not:

```pycon
>>> lgpl = FfmpegEnv(path='/usr/local/bin/ffmpeg-lgpl',
...                  licence=Licence.LGPL21,
...                  filters=frozenset({'lut3d', 'lutrgb'}))
>>> assess_ffmpeg_chain(['lut3d', 'lutrgb'], env=lgpl).tier
<Tier.WEAK_COPYLEFT: 'weak_copyleft'>
>>> assess_ffmpeg_chain(['eq'], env=gpl).reasons[0]
"it reaches filters FFmpeg gates behind --enable-gpl: ('eq',)"
```

### looks.licence.check(assessment, policy, subject, `*`, alternatives=())

Raise unless `policy` admits `assessment`. Returns `None` on pass.

Every component is checked, loudest first, so a composite can never admit
something one of its parts would not — and so the message names the
component that is actually the problem.

A refusal message names, in order: the subject, the tier it needs, the
ceiling in force, *why* (the resolved provider and the dated observations
that decided it), how to opt in, and any lower-tier alternative. A refusal
that only says no is the one people remove.

* **Parameters:**
  * **assessment** ([`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)) – From [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify) or [`assess()`](_autosummary/looks.licence.html.md#looks.licence.assess).
  * **policy** ([`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy)) – The ceiling in force, plus any field-of-use opt-in.
  * **subject** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – What is being refused — an effect name, an implementation id.
  * **alternatives** ([`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Lower-tier implementations of the same capability, named
    in the message.
* **Raises:**
  * [**LicenceForbidden**](_autosummary/looks.licence.html.md#looks.licence.LicenceForbidden) – Off the ladder permanently; no opt-in exists.
  * [**LicenceUnknown**](_autosummary/looks.licence.html.md#looks.licence.LicenceUnknown) – Undeterminable, unverified, or self-contradictory.
  * [**LicenceFieldRestricted**](_autosummary/looks.licence.html.md#looks.licence.LicenceFieldRestricted) – Restricted purpose, and no opt-in was given.
  * [**LicenceCeilingExceeded**](_autosummary/looks.licence.html.md#looks.licence.LicenceCeilingExceeded) – On the ladder, above the ceiling.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### Examples

```pycon
>>> ffmpeg = classify(Terms(
...     provider="ffmpeg", realisation="system", component="binary",
...     spdx="GPL-3.0-or-later", coupling=Coupling.SUBPROCESS,
...     conveyance=Conveyance.FINDS,
...     field_of_use=FieldOfUse.UNRESTRICTED))
>>> check(ffmpeg, DFLT_POLICY, "effect 'gamma'") is None
True
>>> check(ffmpeg, Policy(max_tier=Tier.WEAK_COPYLEFT), "effect 'gamma'")
Traceback (most recent call last):
    ...
looks.licence.LicenceCeilingExceeded: ...
```

The refusal says what it is protecting against, and what to do:

```pycon
>>> try:
...     check(ffmpeg, Policy(max_tier=Tier.WEAK_COPYLEFT), "'gamma'",
...           alternatives=["gamma.ffmpeg.lutyuv"])
... except LicenceCeilingExceeded as e:
...     print(str(e).splitlines()[0])
'gamma' needs tier COPYLEFT_TOOL; the ceiling in force is WEAK_COPYLEFT.
```

### looks.licence.classify(terms, `*`, today=None)

Locate `terms` in the axis space. Applies **no** ceiling.

The branch order is the design, and two things about it are load-bearing.

**A field-restricted assessment still carries its ladder rung.** Dropping
it is how the first version of this design let `Policy(max_tier=PURE,
allow_field_restricted={NON_COMMERCIAL})` admit a subprocess GPL-3
conveying provider: the opt-in was honoured, there was no tier left, and
the ceiling test never ran.

\*\*Record-level unknowns come before the region checks; axis-level unknowns
come after the field check.\*\* If the record cannot be trusted at all — it
is unverified, or the artifact contradicts itself — nothing may be
concluded from its axes. But a row whose reach is unreadable while its
field of use is plainly non-commercial is more usefully refused as
field-restricted, and nothing leaks: opting into that field leaves
`tier is None`, and the ceiling test refuses it as unknown.

### Examples

```pycon
>>> ffmpeg = Terms(provider="ffmpeg", realisation="system",
...                component="binary", spdx="GPL-3.0-or-later",
...                coupling=Coupling.SUBPROCESS,
...                conveyance=Conveyance.FINDS,
...                field_of_use=FieldOfUse.UNRESTRICTED)
>>> a = classify(ffmpeg)
>>> a.verdict, a.tier
(<Verdict.ON_LADDER: 'on_ladder'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>)
```

A field-restricted row keeps its rung, which is what the ceiling test
needs after an opt-in is honoured:

```pycon
>>> nc = Terms(provider="m", realisation="weights:m", component="weights",
...            spdx="GPL-3.0-or-later", coupling=Coupling.SUBPROCESS,
...            conveyance=Conveyance.CONVEYS,
...            field_of_use=FieldOfUse.NON_COMMERCIAL)
>>> classify(nc).verdict, classify(nc).tier
(<Verdict.FIELD_RESTRICTED: 'field_restricted'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)
```

Unknown is a refusal, and it is a *different* refusal:

```pycon
>>> classify(Terms(provider="x", realisation="pypi:x",
...                spdx="LicenseRef-nobody-wrote-one",
...                coupling=Coupling.IN_PROCESS,
...                conveyance=Conveyance.CONVEYS)).verdict
<Verdict.UNKNOWN: 'unknown'>
```

* **Return type:**
  [`Assessment`](_autosummary/looks.licence.html.md#looks.licence.Assessment)

### looks.licence.ffmpeg_terms(env, `*`, realisation='system', today=None)

One probed ffmpeg binary, as [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms).

**The environment is an argument.** This takes an `FfmpegEnv` a
caller probed and never probes for itself, because there is not one ffmpeg
on a machine: measured on the machine this package was written on, `PATH`
is 8.1 / GPL-3 / 481 filters while `imageio-ffmpeg`’s bundled binary is
7.1 / GPL-2 / 484, and the filter sets are non-nested. A component that
probes on its own behalf silently binds to whichever binary was first on
`PATH`.

* **Parameters:**
  * **env** ([`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv)) – From [`looks.environment.probe()`](_autosummary/looks.environment.html.md#looks.environment.probe).
  * **realisation** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – How this binary was obtained — `"system"` for found on
    `PATH`, `"pypi:<dist>"` for one a distribution ships. It is
    what decides [`Conveyance`](_autosummary/looks.licence.html.md#looks.licence.Conveyance), and therefore rung 3 versus 4.
  * **today** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`date`](https://docs.python.org/3/library/datetime.html#datetime.date)]) – Stamped on the evidence; for tests.
* **Return type:**
  [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms)

### Examples

```pycon
>>> gpl = FfmpegEnv(path='/opt/homebrew/bin/ffmpeg',
...                 version='ffmpeg version 8.1',
...                 licence=Licence.GPL3,
...                 filters=frozenset({'lut3d', 'eq'}))
>>> classify(ffmpeg_terms(gpl)).tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

The same source, built without `--enable-gpl`, is two rungs lower —
which is the whole reason a tier cannot be a constant:

```pycon
>>> lgpl = FfmpegEnv(path='/usr/local/bin/ffmpeg-lgpl',
...                  licence=Licence.LGPL21,
...                  filters=frozenset({'lut3d'}))
>>> classify(ffmpeg_terms(lgpl)).tier
<Tier.WEAK_COPYLEFT: 'weak_copyleft'>
```

A binary nobody probed is unknown, and unknown refuses:

```pycon
>>> classify(ffmpeg_terms(FfmpegEnv())).verdict
<Verdict.UNKNOWN: 'unknown'>
```

### looks.licence.is_valid_licence(expression, `*`, known=frozenset({'0BSD', 'AGPL-3.0-only', 'AGPL-3.0-or-later', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'BlueOak-1.0.0', 'CC-BY-4.0', 'CC-BY-NC-4.0', 'CC-BY-NC-SA-4.0', 'CC-BY-SA-4.0', 'CC0-1.0', 'CDDL-1.0', 'EPL-2.0', 'GPL-2.0-only', 'GPL-2.0-or-later', 'GPL-3.0-only', 'GPL-3.0-or-later', 'ISC', 'LGPL-2.1-only', 'LGPL-2.1-or-later', 'LGPL-3.0-only', 'LGPL-3.0-or-later', 'MIT', 'MIT-0', 'MPL-2.0', 'Python-2.0', 'SSPL-1.0', 'Unlicense', 'WTFPL'}))

Whether *expression* is `unknown`, or names from *known* / `LicenseRef-*`
joined by `AND` / `OR` (parentheses ignored).

```pycon
>>> is_valid_licence("Apache-2.0")
True
>>> is_valid_licence("MIT OR LicenseRef-vendor-terms")
True
>>> is_valid_licence("BSD-4-Clause")
False
>>> is_valid_licence("flux-1-dev-non-commercial-license")
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.licence.ledger()

The evidence ledger: what was observed, about whom, and when.

**No tier is stored.** Every row records axes and the dated observations
behind them; the tier comes from [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify), so a reader can check
the derivation rather than trust a label — and the test suite re-derives
every row. Rows are keyed per component, because the compound cases
(OpenCV, moviepy) cannot round-trip through a per-package key.

It is a record of observations, **not a lookup table for a live machine**.
In particular, do not read the `ffmpeg`/`system` row to decide what a
caller’s ffmpeg is: use [`ffmpeg_terms()`](_autosummary/looks.licence.html.md#looks.licence.ffmpeg_terms) on an
[`FfmpegEnv`](_autosummary/looks.environment.html.md#looks.environment.FfmpegEnv) they probed.

### Examples

```pycon
>>> rows = ledger()
>>> len(rows) > 25
True
>>> sorted({t.provider for t in rows})[:4]
['adobe-lut-packs', 'anime4k', 'animegan2-pytorch', 'animeganv2']
```

The tier is derived, and the compound case is why:

```pycon
>>> opencv = terms_for('opencv')
>>> classify(next(t for t in opencv if t.component == 'code')).tier
<Tier.PERMISSIVE: 'permissive'>
>>> assess(opencv).verdict
<Verdict.UNKNOWN: 'unknown'>
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.licence.project_onto_ladder(terms)

Project three axes onto a rung. **This is the policy half.**

Coupling, reach and conveyance go in; a rung or `None` comes out.
[`FieldOfUse`](_autosummary/looks.licence.html.md#looks.licence.FieldOfUse) is deliberately not consulted — it is not commensurable
with copyleft strength and belongs off the ladder entirely.

`None` means *no rung*: an axis is unknown, or the terms are in the
forbidden region. Which of the two it is, is [`classify()`](_autosummary/looks.licence.html.md#looks.licence.classify)’s answer.

Note what conveyance does and does not do. It lifts rung 3 to rung 4 —
conveying a GPL *program* is a source-offer duty you inherit — and it does
nothing anywhere else, because that is the ladder as decided. (Section 5.7
of the decisions document contains one row on the other side of this, the
vendored LGPL shaders; its own manylinux-wheel row contradicts it, and both
cannot hold under one projection.)

### Examples

```pycon
>>> found = Terms(provider="ffmpeg", realisation="system",
...               spdx="GPL-3.0-or-later", component="binary",
...               coupling=Coupling.SUBPROCESS,
...               conveyance=Conveyance.FINDS,
...               field_of_use=FieldOfUse.UNRESTRICTED)
>>> project_onto_ladder(found)
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

The same binary, shipped inside a wheel you declare:

```pycon
>>> project_onto_ladder(
...     Terms(provider="ffmpeg", realisation="pypi:imageio-ffmpeg",
...           spdx="GPL-2.0-or-later", component="binary",
...           coupling=Coupling.SUBPROCESS,
...           conveyance=Conveyance.CONVEYS,
...           field_of_use=FieldOfUse.UNRESTRICTED))
<Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>
```

And linked instead of executed, which is off the ladder:

```pycon
>>> project_onto_ladder(
...     Terms(provider="ultralytics", realisation="pypi:ultralytics",
...           spdx="AGPL-3.0-or-later", coupling=Coupling.IN_PROCESS,
...           conveyance=Conveyance.CONVEYS,
...           field_of_use=FieldOfUse.UNRESTRICTED)) is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Tier`](_autosummary/looks.licence.html.md#looks.licence.Tier)]

### looks.licence.reach_of(spdx)

Map one SPDX identifier onto a [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach).

Compound expressions are **not** parsed. A component needing `AND` or
`OR` is not one component: the conjunction that actually occurs — a
permissive library inside a wheel that also conveys a GPL program — is two
rows with two couplings, not one licence, and joining their axes
manufactures “we link a GPL program in-process”, a fact true of neither.

### Examples

```pycon
>>> reach_of("Apache-2.0")
<Reach.NONE: 'none'>
>>> reach_of("LGPL-3.0-or-later")
<Reach.LIBRARY: 'library'>
>>> reach_of("AGPL-3.0-or-later")
<Reach.NETWORK: 'network'>
```

Unlisted is unknown, which refuses — including the one that is unlisted
deliberately, and every `LicenseRef-*`:

```pycon
>>> reach_of("BSD-4-Clause")
<Reach.UNKNOWN: 'unknown'>
>>> reach_of("Apache-2.0 AND GPL-3.0-or-later")
<Reach.UNKNOWN: 'unknown'>
>>> reach_of("LicenseRef-AnimeGANv2-NonCommercial")
<Reach.UNKNOWN: 'unknown'>
```

* **Return type:**
  [`Reach`](_autosummary/looks.licence.html.md#looks.licence.Reach)

### looks.licence.terms_for(provider, realisation=None, component=None)

Every ledger row matching a provider, optionally narrowed.

Returns **all** matching components, because a provider is assessed by its
worst one and handing back a single row would be the per-package key the
ledger deliberately does not have.

### Examples

```pycon
>>> [t.component for t in terms_for('moviepy')]
['code', 'transitive']
>>> assess(terms_for('moviepy')).tier
<Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>
>>> terms_for('no-such-provider')
()
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.licence.unverified_claims()

What the research explicitly did **not** establish.

Recorded rather than omitted: an unverified claim asserted as fact defeats
the point of the whole design, and the claims here are the ones somebody
will otherwise assume were checked.

### Examples

```pycon
>>> len(unverified_claims()) >= 4
True
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.licence.validate_licence(expression, `*`, known=frozenset({'0BSD', 'AGPL-3.0-only', 'AGPL-3.0-or-later', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'BlueOak-1.0.0', 'CC-BY-4.0', 'CC-BY-NC-4.0', 'CC-BY-NC-SA-4.0', 'CC-BY-SA-4.0', 'CC0-1.0', 'CDDL-1.0', 'EPL-2.0', 'GPL-2.0-only', 'GPL-2.0-or-later', 'GPL-3.0-only', 'GPL-3.0-or-later', 'ISC', 'LGPL-2.1-only', 'LGPL-2.1-or-later', 'LGPL-3.0-only', 'LGPL-3.0-or-later', 'MIT', 'MIT-0', 'MPL-2.0', 'Python-2.0', 'SSPL-1.0', 'Unlicense', 'WTFPL'}))

*expression* itself, or `ValueError` saying how to spell it.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/looks.lut.html.md

# looks.lut

Gradient-map 3D LUTs: a colour ramp in, an Iridas `.cube` out.

A **gradient map** replaces a pixel’s colour with a colour looked up by its
*lightness* alone. It is the right vehicle when a reference’s hue tracks its
lightness — dark to oxblood, mid to crimson, light to coral — and it is the
wrong one otherwise, which is why the first step is always to measure the
reference rather than assume a filter.

Two properties make it the tool for video specifically:

- **It cannot flicker.** The mapping is per-pixel and stateless, so frame *n*
  and frame *n+1* are transformed by the identical function. That is the
  failure mode of every per-frame palette quantiser and of the non-commercial
  cartoon GANs, and it is bought here for free rather than defended against.
  Measured on the first real look, frame-to-frame change came out at
  0.89–1.12x the *source’s own*, i.e. the chain adds none.
- \*\*It is `lut3d`, which is LGPL.\*\* The obvious alternative for a
  colour-shaping pass is `eq`, and `eq` exists only in a GPL build. So the look
  that ships is also the one that is portable.

Two lessons from building the first real look are baked into the defaults and
the validation here, because both cost real work to learn:

- **Do not end the ramp at black.** A first version crushed 16.2% of pixels to
  L\* 0–5 where the measured reference had 0.3%; the reference’s floor was an
  oxblood at L\* 8.22, never black. Setting the dark anchor to the reference’s
  own measured value took the histogram distance from 46.7 to 32.0 pp. So
  [`gradient_map()`](_autosummary/looks.lut.html.md#looks.lut.gradient_map) warns when a ramp’s darkest stop sits below
  [`SHADOW_FLOOR_WARN_L`](_autosummary/looks.lut.html.md#looks.lut.SHADOW_FLOOR_WARN_L), and the default ramps do not go near it.
- **Accents must survive.** A pure ramp erases every hue distinction, including
  ones the reference keeps. The first look kept warm accents (9.35% of pixels,
  every one warm) through a second, hue-keyed ramp blended in by saturation and
  hue proximity — [`Accent`](_autosummary/looks.lut.html.md#looks.lut.Accent) here.

Everything is stdlib. The full 33³ lattice takes ~22 ms in pure Python, so the
headline capability needs no numpy and lives in the zero-dependency tier. The
resulting file is ~950 KB, which is why a `.cube` is \*\*generated into a cache
keyed by the ramp’s content\*\*, never committed: the ramp is the spec, the file
is a build artifact.

```pycon
>>> ramp = Ramp.from_hex([(0.0, '#1B0610'), (50.0, '#D5254A'), (100.0, '#FEF0DC')])
>>> text = cube_text(ramp, size=2)
>>> text.splitlines()[1]
'LUT_3D_SIZE 2'
>>> len(text.splitlines()) - 5          # header lines are 5
8
```

### Module Attributes

| [`SHADOW_FLOOR_WARN_L`](_autosummary/looks.lut.html.md#looks.lut.SHADOW_FLOOR_WARN_L)   | Lightness of the darkest stop below which [`gradient_map()`](_autosummary/looks.lut.html.md#looks.lut.gradient_map) warns.   |
|------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------|
| [`DFLT_CUBE_SIZE`](_autosummary/looks.lut.html.md#looks.lut.DFLT_CUBE_SIZE)        | Default lattice edge length.                                                                                       |
| [`NEGLIGIBLE_WEIGHT`](_autosummary/looks.lut.html.md#looks.lut.NEGLIGIBLE_WEIGHT)     | Accent weights below this are snapped to exactly 0.0.                                                              |
| [`Rgb`](_autosummary/looks.lut.html.md#looks.lut.Rgb)                   | A colour as three floats in `[0, 1]`, sRGB-encoded (not linear).                                                   |
| [`DFLT_CUBE_TITLE`](_autosummary/looks.lut.html.md#looks.lut.DFLT_CUBE_TITLE)       | The one place the default LUT title is written.                                                                    |
| [`GENERATOR_VERSION`](_autosummary/looks.lut.html.md#looks.lut.GENERATOR_VERSION)     | Bumped when the generation algorithm changes in a way that moves a byte.                                           |

### Functions

| [`cube_key`](_autosummary/looks.lut.html.md#looks.lut.cube_key)(spec, \*[, size, title])                | A content hash of everything that determines the file's bytes.                                                         |
|---------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------|
| [`cube_text`](_autosummary/looks.lut.html.md#looks.lut.cube_text)(spec, \*[, size, title])               | Render an Iridas `.cube` for `spec`, as text.                                                                          |
| [`gradient_map`](_autosummary/looks.lut.html.md#looks.lut.gradient_map)(ramp, \*[, accent, contrast, lift]) | Build a [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap), warning about a ramp that reaches black.         |
| [`grey_at`](_autosummary/looks.lut.html.md#looks.lut.grey_at)(level)                                   | The sRGB grey whose CIE `L*` is `level` — the inverse of [`lightness()`](_autosummary/looks.lut.html.md#looks.lut.lightness). |
| [`hex_to_rgb`](_autosummary/looks.lut.html.md#looks.lut.hex_to_rgb)(value)                                | `'#RRGGBB'` (or `'RRGGBB'`) to three floats in `[0, 1]`.                                                               |
| [`lightness`](_autosummary/looks.lut.html.md#looks.lut.lightness)(rgb)                                   | CIE `L*` in `[0, 100]` for an sRGB colour.                                                                             |
| [`linear_to_srgb`](_autosummary/looks.lut.html.md#looks.lut.linear_to_srgb)(c)                                | Inverse of [`srgb_to_linear()`](_autosummary/looks.lut.html.md#looks.lut.srgb_to_linear).                                          |
| [`rgb_to_hex`](_autosummary/looks.lut.html.md#looks.lut.rgb_to_hex)(rgb)                                  | Three floats in `[0, 1]` back to `'#RRGGBB'`.                                                                          |
| [`srgb_to_linear`](_autosummary/looks.lut.html.md#looks.lut.srgb_to_linear)(c)                                | The sRGB electro-optical transfer function.                                                                            |
| [`write_cube`](_autosummary/looks.lut.html.md#looks.lut.write_cube)(spec, path, \*[, size, title])        | Write the `.cube` for `spec` to `path` and return it.                                                                  |

### Classes

| [`Accent`](_autosummary/looks.lut.html.md#looks.lut.Accent)(ramp[, hue, hue_width, ...])         | A second ramp for colours the main ramp should not flatten.               |
|----------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|
| [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap)(ramp[, accent, contrast, lift]) | A ramp, an optional accent, and the tone adjustment applied before both.  |
| [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)(stops)                                 | Colours ordered by lightness — the whole specification of a gradient map. |

### Exceptions

| [`LutError`](_autosummary/looks.lut.html.md#looks.lut.LutError)   | A ramp or lattice that cannot produce a usable LUT.   |
|-------------------------------------------------------------|-------------------------------------------------------|

### *class* looks.lut.Accent(ramp, hue=52.0, hue_width=14.0, min_saturation=0.42, saturation_soft=0.3, strength=0.7)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A second ramp for colours the main ramp should not flatten.

A pure gradient map erases every hue distinction. When the reference keeps
one — the first real look kept warm accents, 9.35% of pixels and every one
warm — a second ramp is blended in, weighted by how saturated the source
pixel is and how close its hue sits to [`hue`](_autosummary/looks.lut.html.md#looks.lut.Accent.hue).

#### ramp

The colours this accent maps to, indexed by lightness exactly as
the main ramp is.

* **Type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### hue

Centre of the hue band to rescue, in degrees.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### hue_width

Gaussian sigma of the hue window, in degrees.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### min_saturation

Below this saturation, weight is zero — an accent keyed
on hue alone would recolour every near-grey pixel whose hue is
numerically nearby but perceptually meaningless.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### saturation_soft

Saturation range over which weight ramps from 0 to 1.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### strength

Maximum blend weight, in `[0, 1]`.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### weight(rgb)

Blend weight for one source colour, in `[0, strength]`.

### Examples

```pycon
>>> gold = Ramp.from_hex([(0.0, '#2A1206'), (100.0, '#FEF6DF')])
>>> a = Accent(ramp=gold)
>>> round(a.weight((0.95, 0.82, 0.15)), 3)      # a saturated amber
0.695
>>> a.weight((0.5, 0.5, 0.5))                   # grey: no hue to rescue
0.0
>>> a.weight((0.15, 0.30, 0.65))                # blue: outside the band
0.0
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.lut.DFLT_CUBE_SIZE *= 33*

Default lattice edge length. 33 is what Resolve, Premiere and ffmpeg’s
`lut3d` all handle natively and is the de-facto interchange size; 17 is
visibly banded on a smooth ramp, 65 is 8x the file for no visible gain.

### looks.lut.DFLT_CUBE_TITLE *= 'looks_gradient_map'*

The one place the default LUT title is written. It reaches the file’s BYTES
(an Iridas `.cube` opens with `TITLE "..."`), so it must also reach
[`cube_key()`](_autosummary/looks.lut.html.md#looks.lut.cube_key) — see that function’s note on the collision this closes.

### looks.lut.GENERATOR_VERSION *= '2'*

Bumped when the generation algorithm changes in a way that moves a byte.
Without it a cache serves artifacts built by an older generator forever, and
nothing anywhere notices: the spec is unchanged, so the address is unchanged,
so the stale file is a hit. This is the “pin everything that affects output”
rule applied to this package’s own code rather than to a dependency.

### *class* looks.lut.GradientMap(ramp, accent=None, contrast=1.0, lift=0.0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A ramp, an optional accent, and the tone adjustment applied before both.

#### ramp

The main lightness-indexed ramp.

* **Type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### accent

An optional second ramp for a hue band the main ramp would
flatten.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Accent`](_autosummary/looks.lut.html.md#looks.lut.Accent)]

#### contrast

Multiplier applied to `L*` around mid-grey before lookup.
`>1` deepens; the first real look used 1.15.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### lift

`L*` offset applied after `contrast`. Negative darkens.

* **Type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### Examples

```pycon
>>> gm = GradientMap(ramp=Ramp.from_hex([(0.0, '#1B0610'), (100.0, '#FEF0DC')]))
>>> rgb_to_hex(gm(( 0.0, 0.0, 0.0)))
'#1B0610'
>>> rgb_to_hex(gm(( 1.0, 1.0, 1.0)))
'#FEF0DC'
```

#### to_dict()

A JSON-able form — the thing that is hashed for the cache key.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.lut.LutError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A ramp or lattice that cannot produce a usable LUT.

### looks.lut.NEGLIGIBLE_WEIGHT *= 1e-09*

Accent weights below this are snapped to exactly 0.0. The hue window is a
Gaussian, so it never truly reaches zero — a blue pixel against a warm accent
scores ~7e-33, which is float noise rather than a blend. Snapping matters
because `weight() == 0.0` is the predicate [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap) uses to skip
the accent lookup entirely, and a predicate that is never true costs a second
ramp evaluation on every one of 35,937 lattice points.

### *class* looks.lut.Ramp(stops)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Colours ordered by lightness — the whole specification of a gradient map.

#### stops

`(L*, rgb)` pairs, strictly increasing in `L*`, at least two.
`L*` outside a stop’s range clamps to the nearest end.

* **Type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]], [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### Examples

```pycon
>>> r = Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')])
>>> rgb_to_hex(r.at(50.0))
'#808080'
>>> rgb_to_hex(r.at(-10.0))     # clamps
'#000000'
```

#### at(level)

The ramp colour at `L*`, linearly interpolated, clamped at the ends.

### Examples

```pycon
>>> r = Ramp.from_hex([(0.0, '#000000'), (50.0, '#FF0000'), (100.0, '#FFFFFF')])
>>> rgb_to_hex(r.at(25.0))
'#800000'
>>> rgb_to_hex(r.at(75.0))
'#FF8080'
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

#### *property* darkest *: [float](https://docs.python.org/3/builtins/functions.html#float)*

`L*` of the darkest stop.

### Examples

```pycon
>>> Ramp.from_hex([(8.2, '#2E0C18'), (100.0, '#FEF0DC')]).darkest
8.2
```

#### *classmethod* from_hex(stops)

Build from `(L*, '#RRGGBB')` pairs.

### Examples

```pycon
>>> Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')]).stops[1][1]
(1.0, 1.0, 1.0)
```

* **Return type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### *classmethod* neutral(`*`, stops=32)

A ramp that is a true identity on greys.

\*\*A two-stop black-to-white ramp is NOT an identity, and that surprises
people.\*\* A ramp interpolates its stop colours in *sRGB* while indexing
on *L\**, and those two curves are not the same one: mid-grey sRGB 0.5
is L\* 53.39, so a naive `[(0, black), (100, white)]` ramp returns
sRGB 0.5339 for it. Measured through ffmpeg, that is an \*\*8/255 shift at
every lattice size\*\* — 17, 33 and 65 alike, which is how you know it is
systematic rather than interpolation error, and it peaks in the
midtones rather than the shadows.

This samples the inverse transfer instead, so greys survive. Use it as
the smoke test for any LUT pipeline: an identity that is not an identity
means the transfer or the lattice order is wrong.

### Examples

```pycon
>>> r = Ramp.neutral()
>>> rgb_to_hex(r.at(lightness((0.5, 0.5, 0.5))))
'#808080'
>>> rgb_to_hex(r.at(0.0)), rgb_to_hex(r.at(100.0))
('#000000', '#FFFFFF')
```

* **Return type:**
  [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp)

#### to_dict()

A JSON-able form, for the cache key and for persisting a Look.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.lut.Rgb

A colour as three floats in `[0, 1]`, sRGB-encoded (not linear).

alias of [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### looks.lut.SHADOW_FLOOR_WARN_L *= 5.0*

Lightness of the darkest stop below which [`gradient_map()`](_autosummary/looks.lut.html.md#looks.lut.gradient_map) warns. The
measured reference’s own floor was L\* 8.22; a ramp reaching L\* 3.6 crushed
16.2% of pixels into the bottom bin where the reference had 0.3%.

### looks.lut.cube_key(spec, `*`, size=33, title='looks_gradient_map')

A content hash of everything that determines the file’s bytes.

A 33-cube is ~950 KB, so a `.cube` is a \*\*build artifact generated into a
cache\*\*, never committed and never carried inside a Look. The ramp is the
spec; this is its address. Two Looks with the same ramp share one file, and
a changed ramp cannot reuse a stale one.

### Examples

```pycon
>>> r = Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')])
>>> a, b = cube_key(r), cube_key(r)
>>> a == b and len(a) == 64
True
>>> cube_key(r, size=17) == cube_key(r, size=33)   # size is identity
False
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.lut.cube_text(spec, `*`, size=33, title='looks_gradient_map')

Render an Iridas `.cube` for `spec`, as text.

The lattice order is the format’s own: **red varies fastest**, then green,
then blue. Getting that backwards produces a file that loads without
complaint and swaps the red and blue axes of every colour, which is the
single easiest way to be wrong here.

* **Parameters:**
  * **spec** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp), [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap)]) – A [`Ramp`](_autosummary/looks.lut.html.md#looks.lut.Ramp) (used with default tone) or a [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap).
  * **size** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Lattice edge length. 2 is legal and useful for tests.
  * **title** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Written into the file’s `TITLE` line.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### Examples

```pycon
>>> ramp = Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')])
>>> text = cube_text(ramp, size=2)
>>> print(text.splitlines()[0])
TITLE "looks_gradient_map"
>>> print(text.splitlines()[1])
LUT_3D_SIZE 2
```

Red fastest: entry 1 is (r=1, g=0, b=0), which for a neutral ramp is a
dark grey rather than a bright one, because red carries only 21% of
luminance.

```pycon
>>> first, second = text.splitlines()[5], text.splitlines()[6]
>>> [round(float(x), 3) for x in first.split()]
[0.0, 0.0, 0.0]
>>> round(float(second.split()[0]), 3)
0.532
```

### looks.lut.gradient_map(ramp, `*`, accent=None, contrast=1.0, lift=0.0)

Build a [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap), warning about a ramp that reaches black.

The warning is the encoded form of a measured mistake: a ramp whose dark end
sat at L\* 3.6 crushed 16.2% of pixels into the bottom bin, where the
reference it was matching had 0.3%. The reference’s own floor was an
oxblood at L\* 8.22 — it had **no true black at all**.

### Examples

```pycon
>>> import warnings
>>> ok = gradient_map(Ramp.from_hex([(8.2, '#2E0C18'), (100.0, '#FEF0DC')]))
>>> ok.ramp.darkest
8.2
```

```pycon
>>> with warnings.catch_warnings(record=True) as w:
...     warnings.simplefilter('always')
...     _ = gradient_map(Ramp.from_hex([(0.0, '#000000'), (100.0, '#FFFFFF')]))
...     print(str(w[0].message)[:43])
ramp reaches L* 0.0, below the L* 5.0 floor
```

* **Return type:**
  [`GradientMap`](_autosummary/looks.lut.html.md#looks.lut.GradientMap)

### looks.lut.grey_at(level)

The sRGB grey whose CIE `L*` is `level` — the inverse of [`lightness()`](_autosummary/looks.lut.html.md#looks.lut.lightness).

### Examples

```pycon
>>> round(grey_at(0.0), 6)
0.0
>>> round(grey_at(100.0), 6)
1.0
>>> round(lightness((grey_at(53.39),) * 3), 2)
53.39
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.lut.hex_to_rgb(value)

`'#RRGGBB'` (or `'RRGGBB'`) to three floats in `[0, 1]`.

### Examples

```pycon
>>> hex_to_rgb('#FFFFFF')
(1.0, 1.0, 1.0)
>>> hex_to_rgb('000000')
(0.0, 0.0, 0.0)
>>> tuple(round(c, 4) for c in hex_to_rgb('#D5254A'))
(0.8353, 0.1451, 0.2902)
>>> hex_to_rgb('#12345')
Traceback (most recent call last):
...
looks.lut.LutError: not a 6-digit hex colour: '#12345'
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### looks.lut.lightness(rgb)

CIE `L*` in `[0, 100]` for an sRGB colour.

This is the axis a gradient map indexes on, and it is deliberately
*perceptual* rather than a naive `(r+g+b)/3` or a coded-Y average: the
whole point of the map is that the output’s lightness ordering matches what
a viewer sees, and the two disagree most on saturated colour, which is
exactly where an extreme look lives.

### Examples

```pycon
>>> round(lightness((0.0, 0.0, 0.0)), 4)
0.0
>>> round(lightness((1.0, 1.0, 1.0)), 4)
100.0
>>> round(lightness((0.5, 0.5, 0.5)), 2)
53.39
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.lut.linear_to_srgb(c)

Inverse of [`srgb_to_linear()`](_autosummary/looks.lut.html.md#looks.lut.srgb_to_linear).

### Examples

```pycon
>>> round(linear_to_srgb(srgb_to_linear(0.37)), 6)
0.37
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.lut.rgb_to_hex(rgb)

Three floats in `[0, 1]` back to `'#RRGGBB'`.

### Examples

```pycon
>>> rgb_to_hex((1.0, 1.0, 1.0))
'#FFFFFF'
>>> rgb_to_hex((0.8353, 0.1451, 0.2902))
'#D5254A'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.lut.srgb_to_linear(c)

The sRGB electro-optical transfer function.

### Examples

```pycon
>>> srgb_to_linear(0.0)
0.0
>>> srgb_to_linear(1.0)
1.0
>>> round(srgb_to_linear(0.5), 4)
0.214
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.lut.write_cube(spec, path, `*`, size=33, title='looks_gradient_map')

Write the `.cube` for `spec` to `path` and return it.

Creates parent directories. Writing is not conditional on the file’s
absence — the caller owns the cache policy, and this owns the bytes.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)


# _autosummary/looks.motion.html.md

# looks.motion

A camera path, compiled to an ffmpeg fragment — the compile half of RULE G.

RULE G splits authored geometry from its compilation. `burns` owns the
**authored** side: a `BurnsPath` with keyframes and easing, which exists
because someone chose it as the shot. `looks` owns the **compiled** side,
because a moving window expressed as `crop=x='iw*(...)'` is ffmpeg vocabulary
and nothing else — the same reason `looks` owns every other filter string.

So this module takes keyframes and returns a string. It does not ease, does not
sample a path, does not decide where a camera should go, and \*\*never imports
burns\*\* — the dependency points `burns -> looks`, which is legal because
`looks` is stdlib-only, and the reverse stays forbidden because `burns`
pulls `moviepy`, which pulls a GPL ffmpeg binary. A window here is anything
with `.x`/`.y`/`.w`/`.h` in burns’ normalised, top-left, window-fraction
convention. Adopting a third rect convention is the mistake `muvid.CropWindow`’s
docstring already exists to prevent.

Easing lives on the far side of this boundary on purpose. An eased path is
sampled by its owner into as many keyframes as it needs, and what arrives here
is interpolated **linearly** between them. That is not a limitation being
tolerated; it is what makes the seam a seam: `looks` never has to know what
`ease_in_out_cubic` means, and `burns` never has to know what `in_time` is.

### Which filter, and why it is not a matter of taste

Measured on ffmpeg 8.1, 2026-09-02 — the full transcript is
`docs/research/00f_motion_filters_evidence.md`.

The third row is the one that decides the module. `crop`’s `w`/`h` do not
merely evaluate once — `t` is not in scope for them and the filter \*\*refuses
to configure\*\*, which is structural: a filter link has one fixed frame size. So
a Ken Burns path, which is a zoom by definition, is not compilable to `crop`
at all.

This **overturns a recorded fleet fact.** `muvid._crop_filter`’s docstring —
propagated by two of this package’s own research notes into a warning aimed at
the `burns` owner — says  *“Not zoompan: its expression vocabulary has no t at
all, and it duplicates frames on video input.”* Both premises are true and the
conclusion is wrong: `t` is undefined but `in_time` is not, and the
duplication is the default `d` rather than a property of the filter (`d=1`
gives exactly 1:1, measured 20 frames from 20). `muvid`’s own code is correct
— it compiles a *pan*, which is the case where `crop` is right and simpler.

Four `zoompan` traps are compiled away here so that no caller has to
remember them, the last one only when asked:

- its `x`/`y` are in **original input pixels**, not zoomed ones (60.5 dB
  against the reference versus 6.3 dB for the other reading);
- its `fps` **silently retimes** — at `fps=25` on a 10 fps source the frame
  count is unchanged and the clip is 60% shorter, so it is required here, never
  defaulted;
- its `zoom` is one scalar, so the visible window is always geometrically
  similar to the source frame, and a window that is not is refused rather than
  distorted on one axis;
- it **rounds the window to whole input pixels** (even ones on 4:2:0), so a slow push
  stalls and jumps, and a pan through `crop` does too. `compile_motion(oversample=)`
  enlarges the input until a step is too small to see.

### Module Attributes

| [`EPSILON`](_autosummary/looks.motion.html.md#looks.motion.EPSILON)                | Two normalised fractions are the same window edge within this.                                                                                                                                                                                     |
|-------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`PRECISION`](_autosummary/looks.motion.html.md#looks.motion.PRECISION)              | How many decimals of a normalised fraction reach the filter string.                                                                                                                                                                                |
| [`MAX_ZOOM`](_autosummary/looks.motion.html.md#looks.motion.MAX_ZOOM)               | against a reference built with `crop``+``scale`, z=10 scores 54.4 dB and z=12 scores 13.2 dB — the second is not a worse rendering of the window asked for, it is a correct rendering of a different one.                                          |
| [`MIN_WINDOW_FRACTION`](_autosummary/looks.motion.html.md#looks.motion.MIN_WINDOW_FRACTION)    | The consequence of [`MAX_ZOOM`](_autosummary/looks.motion.html.md#looks.motion.MAX_ZOOM), in the units this module speaks.                                                                                                                                     |
| [`ASPECT_TOLERANCE`](_autosummary/looks.motion.html.md#looks.motion.ASPECT_TOLERANCE)       | How far two windows' aspect ratios may differ, relatively, and still count as the same shape.                                                                                                                                                      |
| [`TIMEBASE_RESET`](_autosummary/looks.motion.html.md#looks.motion.TIMEBASE_RESET)         | Prepended to a moving `crop` and never to a static one.                                                                                                                                                                                            |
| [`SLOW_MOVE_PX_PER_FRAME`](_autosummary/looks.motion.html.md#looks.motion.SLOW_MOVE_PX_PER_FRAME) | A move whose fastest window edge travels less than this many INPUT pixels per frame is "slow": `zoompan` and `crop` round the window's corner to whole input pixels, so frames repeat and the window then jumps (a judder, not a glide; looks#84). |
| [`MAX_AUTO_OVERSAMPLE`](_autosummary/looks.motion.html.md#looks.motion.MAX_AUTO_OVERSAMPLE)    | How large `oversample="auto"` lets the moving filter's input get, in delivery sizes (each way, so 4 is at most 16 times the delivery's pixels).                                                                                                    |
| [`STEP_TARGET_PX`](_autosummary/looks.motion.html.md#looks.motion.STEP_TARGET_PX)         | One input pixel, as a fraction of an output pixel, that a step may not exceed.                                                                                                                                                                     |
| [`OVERSAMPLE_SLACK`](_autosummary/looks.motion.html.md#looks.motion.OVERSAMPLE_SLACK)       | an input one pixel short of enough would otherwise be doubled.                                                                                                                                                                                     |

### Functions

| [`compile_motion`](_autosummary/looks.motion.html.md#looks.motion.compile_motion)(keyframes, \*[, output, fps, ...])   | A camera path to an ffmpeg fragment, filter chosen by what the path does.                                                           |
|------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|
| [`crop_fragment`](_autosummary/looks.motion.html.md#looks.motion.crop_fragment)(keyframes)                            | A path of constant window size, compiled to `crop`.                                                                                 |
| [`is_source_shaped`](_autosummary/looks.motion.html.md#looks.motion.is_source_shaped)(keyframes)                         | Is every window geometrically similar to the whole frame?                                                                           |
| [`is_static`](_autosummary/looks.motion.html.md#looks.motion.is_static)(keyframes)                                | Does the window never move? Then no clock is needed at all.                                                                         |
| [`oversample_factor`](_autosummary/looks.motion.html.md#looks.motion.oversample_factor)(keyframes, \*, output, fps)       | How many times the delivery size the moving filter's input should be, so a slow move glides (looks#84); 1 when nothing needs doing. |
| [`ramp`](_autosummary/looks.motion.html.md#looks.motion.ramp)(points, clock)                                 | Piecewise-linear interpolation of `points` as one ffmpeg expression.                                                                |
| [`reframe`](_autosummary/looks.motion.html.md#looks.motion.reframe)(keyframes, \*[, aspect_tolerance])          | Split a path into a static reframing crop and a path relative to it.                                                                |
| [`zoompan_fragment`](_autosummary/looks.motion.html.md#looks.motion.zoompan_fragment)(keyframes, \*, output, fps)        | A path whose window size varies, compiled to `zoompan`.                                                                             |
| [`zooms`](_autosummary/looks.motion.html.md#looks.motion.zooms)(keyframes)                                    | Does the window's SIZE change? That is the question that picks a filter.                                                            |

### Classes

| [`Keyframe`](_autosummary/looks.motion.html.md#looks.motion.Keyframe)(t, window)            | A window, at a time in seconds from the start of the clip.                                                       |
|---------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------|
| [`Window`](_autosummary/looks.motion.html.md#looks.motion.Window)(x, y, w, h)             | A concrete [`WindowLike`](_autosummary/looks.motion.html.md#looks.motion.WindowLike), for callers who do not already have one. |
| [`WindowLike`](_autosummary/looks.motion.html.md#looks.motion.WindowLike)(\*args, \*\*kwargs) | Burns' convention: normalised, top-left origin, window fractions.                                                |

### Exceptions

| [`MotionError`](_autosummary/looks.motion.html.md#looks.motion.MotionError)   | A path that cannot be compiled, or that would compile to a lie.   |
|----------------------------------------------------------------|-------------------------------------------------------------------|

### looks.motion.ASPECT_TOLERANCE *= 1e-06*

How far two windows’ aspect ratios may differ, relatively, and still count as
the same shape. Float noise only — this is NOT a place to absorb quantisation.
A caller reading windows out of integer pixel boxes (burns’ `sample_box` does)
gets ratios spread by up to a pixel’s worth, and the fix is for that caller to
normalise the aspect it intended, not for this to look the other way: widening
it here would silently render a shape nobody asked for.

### looks.motion.EPSILON *= 1e-09*

Two normalised fractions are the same window edge within this. Tighter than
any authoring tool’s precision and looser than float noise from easing
arithmetic, which is where these numbers come from.

### *class* looks.motion.Keyframe(t, window)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A window, at a time in seconds from the start of the clip.

```pycon
>>> Keyframe(0.0, Window.full())
Keyframe(t=0.0, window=Window(x=0.0, y=0.0, w=1.0, h=1.0))
```

### looks.motion.MAX_AUTO_OVERSAMPLE *= 4*

How large `oversample="auto"` lets the moving filter’s input get, in delivery sizes
(each way, so 4 is at most 16 times the delivery’s pixels). Each step of the move should
fall below half an output pixel, which a deep zoom would ask 20x for; those pixels are
the cost, so the automatic choice is capped and `oversample=` is the way past it.

### looks.motion.MAX_ZOOM *= 10.0*

against a
reference built with `crop``+``scale`, z=10 scores 54.4 dB and z=12 scores
13.2 dB — the second is not a worse rendering of the window asked for, it is
a correct rendering of a different one. So the smallest window `zoompan`
can show is 1/10 of the frame, and asking for less is refused here rather
than honoured as something else.

* **Type:**
  `zoompan` clamps its `zoom` here, **silently**. Measured

### looks.motion.MIN_WINDOW_FRACTION *= 0.1*

The consequence of [`MAX_ZOOM`](_autosummary/looks.motion.html.md#looks.motion.MAX_ZOOM), in the units this module speaks.

### *exception* looks.motion.MotionError

Bases: [`GeometryError`](_autosummary/looks.geometry.html.md#looks.geometry.GeometryError)

A path that cannot be compiled, or that would compile to a lie.

### looks.motion.OVERSAMPLE_SLACK *= 0.02*

an
input one pixel short of enough would otherwise be doubled.

* **Type:**
  How much of one more whole multiple an input may lack and still be left as it is

### looks.motion.PRECISION *= 6*

How many decimals of a normalised fraction reach the filter string. At 1e-6
of a 3840-pixel frame that is 0.004 px — far below the integer rounding both
filters do anyway, and it keeps the emitted string readable.

### looks.motion.SLOW_MOVE_PX_PER_FRAME *= 1.0*

A move whose fastest window edge travels less than this many INPUT pixels per frame is
“slow”: `zoompan` and `crop` round the window’s corner to whole input pixels, so
frames repeat and the window then jumps (a judder, not a glide; looks#84).

### looks.motion.STEP_TARGET_PX *= 0.5*

One input pixel, as a fraction of an output pixel, that a step may not exceed.

### looks.motion.TIMEBASE_RESET *= 'setpts=PTS-STARTPTS'*

Prepended to a moving `crop` and never to a static one. `t` must start at
0 for a ramp to mean anything; adding it unconditionally would change a path
that already works. Inherited verbatim, reason included, from
`muvid.footage.assemble._crop_filter`.

### *class* looks.motion.Window(x, y, w, h)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A concrete [`WindowLike`](_autosummary/looks.motion.html.md#looks.motion.WindowLike), for callers who do not already have one.

```pycon
>>> Window(0.25, 0.25, 0.5, 0.5)
Window(x=0.25, y=0.25, w=0.5, h=0.5)
```

The whole frame is the identity window:

```pycon
>>> Window.full()
Window(x=0.0, y=0.0, w=1.0, h=1.0)
```

#### *classmethod* full()

The window covering the whole frame.

* **Return type:**
  [`Window`](_autosummary/looks.motion.html.md#looks.motion.Window)

### *class* looks.motion.WindowLike(\*args, \*\*kwargs)

Bases: [`Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol)

Burns’ convention: normalised, top-left origin, window fractions.

Structural on purpose — `burns.Rect` satisfies it without `looks`
importing `burns`, and so does anything else a caller already has.

### looks.motion.compile_motion(keyframes, `*`, output=None, fps=None, aspect_tolerance=1e-06, oversample=1, source=None)

A camera path to an ffmpeg fragment, filter chosen by what the path does.

The one entry point. Which filter is not a caller’s decision, because it is
not a matter of taste — it follows from whether the window’s size varies,
and getting it wrong is a configure-time error or a silent retime.

A static window needs no clock:

```pycon
>>> compile_motion([Keyframe(0, Window(0, 0, 0.5, 0.5))])
"crop=w='iw*0.5':h='ih*0.5':x='iw*0':y='ih*0'"
```

A pan compiles to `crop` and needs nothing else:

```pycon
>>> print(compile_motion([
...     Keyframe(0.0, Window(0.0, 0.0, 0.5, 1.0)),
...     Keyframe(2.0, Window(0.5, 0.0, 0.5, 1.0)),
... ]))
setpts=PTS-STARTPTS,crop=w='iw*0.5':h='ih*1':x='iw*(0+(0.5)*min(max((t-0)/2,0),1))':y='ih*0'
```

A pan given a delivery size is scaled to it, because `crop` otherwise
emits the window’s own odd-numbered pixel size and the encoder refuses:

```pycon
>>> compile_motion(
...     [Keyframe(0.0, Window(0.0, 0.0, 0.5, 1.0)),
...      Keyframe(2.0, Window(0.5, 0.0, 0.5, 1.0))],
...     output=Size(1280, 720),
... ).endswith(",scale=1280:720")
True
```

A zoom compiles to `zoompan`, and must be told the delivery size and the
source’s rate:

```pycon
>>> fragment = compile_motion(
...     [Keyframe(0, Window.full()), Keyframe(3, Window(0.1, 0.1, 0.8, 0.8))],
...     output=Size(1280, 720), fps=25,
... )
>>> fragment.startswith("zoompan=d=1:s=1280x720:fps=25:")
True
```

A zooming path whose windows are not the source’s shape — the Ken Burns
case, a 4:3 still delivered at 16:9 — is **reframed** rather than refused:
a static crop to the windows’ aspect is emitted first, and the motion runs
inside it. See [`reframe()`](_autosummary/looks.motion.html.md#looks.motion.reframe).

```pycon
>>> compile_motion(
...     [Keyframe(0.0, Window(0.0, 0.2, 1.0, 0.5)),
...      Keyframe(2.0, Window(0.1, 0.3, 0.8, 0.4))],
...     output=Size(1920, 1080), fps=25,
... ).startswith("crop=")
True
```

A slow move can be **oversampled** (looks#84): both filters round their window to whole
input pixels, so a move under a pixel per frame judders. `oversample="auto"` puts a
`scale` ahead of the filter when some moving segment is slow, by the smallest whole
number that brings each step under half an output pixel, or as near as an input
[`MAX_AUTO_OVERSAMPLE`](_autosummary/looks.motion.html.md#looks.motion.MAX_AUTO_OVERSAMPLE) times the delivery size gets. A whole number asks for an
input of about that many times the delivery size, slow or not, and nothing is added
when the source already has it. The enlarged input is what it costs.

Give `source`, the size of the incoming frame, when it is known: “slow” is then
judged in its own pixels rather than taking it to be about the delivery size.

The default is `1` (off) for now: the scale makes even an unmoved frame differ
slightly from the source, and consumers assert on the fragment’s shape.

On 4:2:0 input both filters round to EVEN pixels (measured on 9.0.1: 24 px over 48
frames is 23 steps on `yuv444p` and 11 on `yuv420p`). An oversampled pan asks
`crop` for `exact`; `zoompan` has no such option, so a zoom’s steps are twice
what `"auto"` counts on, and a larger number helps.

```pycon
>>> push = [Keyframe(0, Window.full()), Keyframe(10, Window(0.035, 0.035, 0.93, 0.93))]
>>> slow = compile_motion(
...     push, output=Size(1920, 1080), fps=24, oversample="auto", source=Size(1920, 1080)
... )
>>> slow.startswith("scale=iw*3:ih*3:flags=bicubic,zoompan=")
True
```

A pan is oversampled only when it has an `output` to come back down to; `"auto"`
also needs `fps` to tell how slow it is, and leaves the pan alone without them.

* **Raises:**
  [**MotionError**](_autosummary/looks.motion.html.md#looks.motion.MotionError) – If a zoom is asked for without `output` and `fps`.
      They are not defaultable: `zoompan`’s own `fps` default retimes
      the clip, and there is no honest guess for a delivery size. Also if
      `oversample` is neither `"auto"` nor a positive whole number, or
      forces a factor on a pan that has no `output`.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.motion.crop_fragment(keyframes)

A path of constant window size, compiled to `crop`.

Normalised fractions become pixels only once the source dimensions are
known, and the only thing that knows them is ffmpeg — hence `iw`/`ih`
rather than arithmetic here. That is what makes the fragment
resolution-independent and input-index-free, which is what lets a consumer
splice it into a filter string it already owns.

```pycon
>>> crop_fragment([Keyframe(0, Window(0.25, 0.1, 0.5, 0.5))])
"crop=w='iw*0.5':h='ih*0.5':x='iw*0.25':y='ih*0.1'"
```

A moving window gets its clock reset, and only then:

```pycon
>>> print(crop_fragment([
...     Keyframe(0, Window(0, 0, 0.5, 1)),
...     Keyframe(2, Window(0.5, 0, 0.5, 1)),
... ]))
setpts=PTS-STARTPTS,crop=w='iw*0.5':h='ih*1':x='iw*(0+(0.5)*min(max((t-0)/2,0),1))':y='ih*0'
```

* **Raises:**
  [**MotionError**](_autosummary/looks.motion.html.md#looks.motion.MotionError) – If the window’s size varies. `crop`’s `w`/`h` do not
      accept `t` — the filter refuses to configure — so this is not a
      missing feature that could be added later.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.motion.is_source_shaped(keyframes)

Is every window geometrically similar to the whole frame?

The condition `zoompan` needs, in the units this module speaks. A window’s
pixel aspect is `(w*iw)/(h*ih)` and the source’s is `iw/ih`, so the two
are similar exactly when the normalised `w` and `h` are equal — which is
why this reads as a suspiciously simple comparison.

```pycon
>>> is_source_shaped([Keyframe(0, Window(0.1, 0.1, 0.5, 0.5))])
True
>>> is_source_shaped([Keyframe(0, Window(0, 0, 1.0, 0.5))])
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.motion.is_static(keyframes)

Does the window never move? Then no clock is needed at all.

```pycon
>>> a, b = Window(0, 0, 0.5, 0.5), Window(0, 0, 0.5, 0.5)
>>> is_static([Keyframe(0, a), Keyframe(2, b)])
True
>>> is_static([Keyframe(0, a), Keyframe(2, Window(0.5, 0, 0.5, 0.5))])
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.motion.oversample_factor(keyframes, `*`, output, fps, source=None, cap=4)

How many times the delivery size the moving filter’s input should be, so a slow
move glides (looks#84); 1 when nothing needs doing.

The filter rounds the window corner to whole input pixels. Where the fastest window
edge moves under [`SLOW_MOVE_PX_PER_FRAME`](_autosummary/looks.motion.html.md#looks.motion.SLOW_MOVE_PX_PER_FRAME) input pixels per frame, that rounding
shows, and this is the smallest whole number that brings a rounding step under
[`STEP_TARGET_PX`](_autosummary/looks.motion.html.md#looks.motion.STEP_TARGET_PX) in every slow segment, at most `cap`. A fast segment asks for
nothing, however deep its window.

`source` is the size of the frame the windows are fractions of. Omitted, it is taken
to be about the delivery size. Given, a small source delivered large is judged by its
own pixels (it judders at speeds a big one would not), and one that already has the
pixels needs no scaling.

```pycon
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
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### looks.motion.ramp(points, clock)

Piecewise-linear interpolation of `points` as one ffmpeg expression.

A sum of clamped ramps rather than nested `if()`: it is exact at every
knot, linear between them, and — the property that matters — \*\*flat outside
the path on both sides\*\*, because every term saturates. That is the clamping
`muvid._crop_filter` does at two keyframes, generalised to N without
growing a branch.

```pycon
>>> ramp([(0.0, 10.0)], "t")
'10'
>>> ramp([(0.0, 0.0), (2.0, 1.0)], "t")
'(0+(1)*min(max((t-0)/2,0),1))'
```

Held before the first keyframe and after the last, which is what stops a
clip that outlives its path from drifting off the end:

```pycon
>>> ramp([(1.0, 5.0), (3.0, 9.0)], "in_time")
'(5+(4)*min(max((in_time-1)/2,0),1))'
```

A segment that does not move contributes `0 * something`, so it is not
emitted; an axis that never moves collapses to the constant it is. This is
not cosmetic — it is the difference between ffmpeg evaluating an expression
per frame and reading a number once:

```pycon
>>> ramp([(0.0, 0.4), (2.0, 0.4), (5.0, 0.9)], "t")
'(0.4+(0.5)*min(max((t-2)/3,0),1))'
>>> ramp([(0.0, 0.25), (2.0, 0.25)], "t")
'0.25'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.motion.reframe(keyframes, `*`, aspect_tolerance=1e-06)

Split a path into a static reframing crop and a path relative to it.

`zoompan`’s `zoom` is one scalar, so it can only ever show a window
similar to its input. A Ken Burns path over a 4:3 still delivered at 16:9 is
therefore not directly compilable — and that is the headline case, not an
edge one.

The fix is derived geometry, which is why it lives here rather than with
whoever authored the path: nobody *chooses* the reframe, it falls out of the
mismatch between the source’s shape and the delivery’s. Crop the source once
to the windows’ own aspect, then move within that — and the windows, being
that aspect, are similar to it.

The crop is the **bounding box of every window**, grown on one axis to reach
the required aspect and nudged to stay inside the frame. Bounding box rather
than a centred crop because a centred one can exclude a window the path
actually visits, which would silently reframe the shot.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Window`](_autosummary/looks.motion.html.md#looks.motion.Window)], [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Keyframe`](_autosummary/looks.motion.html.md#looks.motion.Keyframe), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]]
* **Returns:**
  `(None, keyframes)` when no reframe is needed — so a path that already
  worked compiles to the identical fragment it did before. Otherwise the
  crop and the path re-expressed against it.

A path already shaped like its source needs nothing:

```pycon
>>> reframe([Keyframe(0, Window(0.25, 0.25, 0.5, 0.5))])[0] is None
True
```

A 16:9-shaped window over a square-normalised frame is reframed, and the
re-expressed window comes out square — which is what `zoompan` requires:

```pycon
>>> crop, path = reframe([Keyframe(0, Window(0.0, 0.25, 1.0, 0.5))])
>>> crop
Window(x=0.0, y=0.25, w=1.0, h=0.5)
>>> path[0].window
Window(x=0.0, y=0.0, w=1.0, h=1.0)
```

* **Raises:**
  [**MotionError**](_autosummary/looks.motion.html.md#looks.motion.MotionError) – If the windows are not all the same shape (an anisotropic
      zoom, which `zoompan` cannot express at all), or if the source
      cannot supply a frame of the needed aspect containing the whole path.
* **Return type:**
  [*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[*Window*](_autosummary/looks.motion.html.md#looks.motion.Window) | *None*, [*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[*Keyframe*](_autosummary/looks.motion.html.md#looks.motion.Keyframe), …]]

### looks.motion.zoompan_fragment(keyframes, `*`, output, fps, aspect_tolerance=1e-06)

A path whose window size varies, compiled to `zoompan`.

* **Parameters:**
  * **output** ([`Size`](_autosummary/looks.geometry.html.md#looks.geometry.Size)) – The delivery size. `zoompan` must be told one — it resamples
    the window to a fixed output rather than emitting the window’s own
    pixels.
  * **fps** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – **The source’s frame rate**, required rather than defaulted.
    `zoompan`’s own default is 25, and passing the wrong one preserves
    the frame *count* while restamping it: 20 frames at 10 fps became 20
    frames at 25 fps, i.e. a 2.0 s clip silently became 0.8 s. A frame
    count check — the obvious check — passes in both cases.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

```pycon
>>> zoompan_fragment(
...     [Keyframe(0, Window.full()), Keyframe(2, Window(0.25, 0.25, 0.5, 0.5))],
...     output=Size(1920, 1080), fps=30,
... )
"zoompan=d=1:s=1920x1080:fps=30:z='1/(1+(-0.5)*min(max((in_time-0)/2,0),1))':x='iw*(0+(0.25)*min(max((in_time-0)/2,0),1))':y='ih*(0+(0.25)*min(max((in_time-0)/2,0),1))'"
```

* **Raises:**
  [**MotionError**](_autosummary/looks.motion.html.md#looks.motion.MotionError) – If any window is not geometrically similar to the source
      frame. `zoom` is a single scalar, so the visible region is always
      `(iw/zoom, ih/zoom)` — one axis cannot be zoomed differently from
      the other, and honouring one while distorting the other silently is
      the failure this refuses.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.motion.zooms(keyframes)

Does the window’s SIZE change? That is the question that picks a filter.

```pycon
>>> full, half = Window.full(), Window(0.25, 0.25, 0.5, 0.5)
>>> zooms([Keyframe(0, full), Keyframe(2, half)])
True
```

A pan is a move at constant size, and does not zoom:

```pycon
>>> zooms([Keyframe(0, Window(0, 0, 0.5, 1)), Keyframe(2, Window(0.5, 0, 0.5, 1))])
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)


# _autosummary/looks.params.html.md

# looks.params

One parameter schema per effect: names, types, defaults and bounds, once.

An effect’s parameters used to live in three places that could drift: the
compiler lambdas (a default read with `params.get(name, DFLT)`), the
effect-level checks in `looks.compile` (ranges), and the research catalogue.
Unknown keys were ignored, so `colorbalance` with `shadow=` (singular)
compiled to an identity grade without a word.

[`EFFECT_PARAMS`](_autosummary/looks.params.html.md#looks.params.EFFECT_PARAMS) is the single declaration. It is read by
[`check_params()`](_autosummary/looks.params.html.md#looks.params.check_params) (`looks.compile` calls it before an implementation is
chosen, so every implementation of an effect accepts the same documents) and by
[`with_defaults()`](_autosummary/looks.params.html.md#looks.params.with_defaults) (`looks.compile` fills defaults before a compiler or
cost estimator runs, so the compilers read `p["sigma"]`, never a second copy
of the default). Keyed by EFFECT, never by implementation: two implementations
of one effect must not disagree on what an omitted parameter means (rule 29b),
and a check inside one compiler is a check the licence tier can switch off.

An effect with no entry here is unchecked: a caller’s own registered effects
are theirs to validate. A parameter declared without a default stays absent
when omitted, and the compiler decides (usually by refusing).

The checks refuse what ffmpeg would silently change or what is not a number:
`True` and `"0.5"` are not floats, `inf` and `nan` are not finite,
`7.9` is not a whole number (it would be emitted as `7`).

### Examples

```pycon
>>> check_params("grain", {"strength": 7})
>>> check_params("grain", {"strenght": 7})
Traceback (most recent call last):
...
looks.params.ParamError: grain: unknown parameter 'strenght'; it takes ['seed', 'strength']
>>> with_defaults("grain", {"seed": 3})["strength"]
8
```

### Module Attributes

| [`NO_DEFAULT`](_autosummary/looks.params.html.md#looks.params.NO_DEFAULT)              | A parameter with no default is left absent when omitted.                                                                                                                                            |
|--------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`DFLT_VIGNETTE_ANGLE`](_autosummary/looks.params.html.md#looks.params.DFLT_VIGNETTE_ANGLE)     | Vignette half-angle, radians.                                                                                                                                                                       |
| [`MAX_VIGNETTE_ANGLE`](_autosummary/looks.params.html.md#looks.params.MAX_VIGNETTE_ANGLE)      | `vignette` clips its angle to [0, PI/2] instead of refusing, so a larger one would compile to a picture nobody asked for.                                                                           |
| [`MAX_BLUR_SIGMA`](_autosummary/looks.params.html.md#looks.params.MAX_BLUR_SIGMA)          | `gblur` refuses a larger sigma ("Result too large"; 9.0 and 6.1).                                                                                                                                   |
| [`DFLT_HALATION_TINT`](_autosummary/looks.params.html.md#looks.params.DFLT_HALATION_TINT)      | film halation is the red layer scattering back off the base.                                                                                                                                        |
| [`MAX_GRAIN_STRENGTH`](_autosummary/looks.params.html.md#looks.params.MAX_GRAIN_STRENGTH)      | `noise`'s `alls` range is 0..100.                                                                                                                                                                   |
| [`DFLT_GRAIN_SEED`](_autosummary/looks.params.html.md#looks.params.DFLT_GRAIN_SEED)         | Pinned rather than ffmpeg's own default, for portability across builds.                                                                                                                             |
| [`MAX_GRAIN_SEED`](_autosummary/looks.params.html.md#looks.params.MAX_GRAIN_SEED)          | `noise`'s `all_seed` tops out at INT_MAX; its `-1` (a random seed) is below the range on purpose, since a seed is what makes grain reproducible.                                                    |
| [`DFLT_WEAVE_AMPLITUDE`](_autosummary/looks.params.html.md#looks.params.DFLT_WEAVE_AMPLITUDE)    | Gate-weave wander, in pixels either side of centre.                                                                                                                                                 |
| [`DFLT_WEAVE_FREQUENCY`](_autosummary/looks.params.html.md#looks.params.DFLT_WEAVE_FREQUENCY)    | Horizontal and vertical wander, Hz.                                                                                                                                                                 |
| [`DFLT_INTERP`](_autosummary/looks.params.html.md#looks.params.DFLT_INTERP)             | `lut3d`'s interpolation.                                                                                                                                                                            |
| [`MAX_CUBE_SIZE`](_autosummary/looks.params.html.md#looks.params.MAX_CUBE_SIZE)           | The largest `.cube` grid worth asking for (size\*\*3 entries; ffmpeg's own limit is 256).                                                                                                           |
| [`INTERP_MODES`](_autosummary/looks.params.html.md#looks.params.INTERP_MODES)            | `lut3d`'s `interp` values.                                                                                                                                                                          |
| [`MAX_POSTERIZE_LEVELS`](_autosummary/looks.params.html.md#looks.params.MAX_POSTERIZE_LEVELS)    | One code value per level on an 8-bit channel; more levels than that is the identity, and an absurd count only makes a huge expression.                                                              |
| [`MAX_FLATTEN_SPATIAL`](_autosummary/looks.params.html.md#looks.params.MAX_FLATTEN_SPATIAL)     | sigmaS 0..512, sigmaR 0..1, planes a 4-bit mask.                                                                                                                                                    |
| [`DFLT_RIPPLE_AMPLITUDE`](_autosummary/looks.params.html.md#looks.params.DFLT_RIPPLE_AMPLITUDE)   | The ripple warp (issue #49), normalised so one look reads the same at any size.                                                                                                                     |
| [`DFLT_RIPPLE_WAVELENGTHS`](_autosummary/looks.params.html.md#looks.params.DFLT_RIPPLE_WAVELENGTHS) | The two ripple harmonics' wavelengths, as fractions of the frame's height.                                                                                                                          |
| [`DFLT_RIPPLE_BLOOM`](_autosummary/looks.params.html.md#looks.params.DFLT_RIPPLE_BLOOM)       | Peak weight of the blurred, brightened copy mixed in at the middle.                                                                                                                                 |
| [`CURVES_CHANNELS`](_autosummary/looks.params.html.md#looks.params.CURVES_CHANNELS)         | `looks` channel names to ffmpeg `curves` option names.                                                                                                                                              |
| [`COLORBALANCE_ZONES`](_autosummary/looks.params.html.md#looks.params.COLORBALANCE_ZONES)      | `colorbalance` tonal zones, keyed to the letter its options end in.                                                                                                                                 |
| [`DEPTH_CARRIED_FORMATS`](_autosummary/looks.params.html.md#looks.params.DEPTH_CARRIED_FORMATS)   | Formats whose bit depth survives a step registered with `keeps_depth` (`EffectRegistry.register`), so `compile_look` may carry the clip's format past such a step for the depth checks (issue #52). |
| [`EFFECT_PARAMS`](_autosummary/looks.params.html.md#looks.params.EFFECT_PARAMS)           | Effect -> its parameters.                                                                                                                                                                           |
| [`PARAM_HINTS`](_autosummary/looks.params.html.md#looks.params.PARAM_HINTS)             | A refused key that deserves more than "unknown parameter".                                                                                                                                          |

### Functions

| [`anything`](_autosummary/looks.params.html.md#looks.params.anything)(name[, default])                        | A key the effect takes whose shape its compiler owns (a path, a size, a ramp).   |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`as_emitted`](_autosummary/looks.params.html.md#looks.params.as_emitted)(value)                                | A number as the compilers write it into a filter string, read back.              |
| [`check_params`](_autosummary/looks.params.html.md#looks.params.check_params)(effect, params, \*[, schemas, ...]) | Refuse an unknown key or a value the effect could not honour.                    |
| [`choice`](_autosummary/looks.params.html.md#looks.params.choice)(name, options[, default])                 | One of a closed set of strings (an ffmpeg option's enum).                        |
| [`curve`](_autosummary/looks.params.html.md#looks.params.curve)(name)                                      | At least two `(x, y)` points in 0..1 with x strictly increasing.                 |
| [`flag`](_autosummary/looks.params.html.md#looks.params.flag)(name[, default])                            | A bool, not truthiness: `"false"` would otherwise be true.                       |
| [`is_whole`](_autosummary/looks.params.html.md#looks.params.is_whole)(value)                                  | A number ffmpeg can take as an integer option without it being changed.          |
| [`real`](_autosummary/looks.params.html.md#looks.params.real)(name[, default, low, high, low_open, ...])  | A finite number, optionally bounded.                                             |
| [`text`](_autosummary/looks.params.html.md#looks.params.text)(name[, default])                            | A free-text parameter: must be a string.                                         |
| [`vector`](_autosummary/looks.params.html.md#looks.params.vector)(name, length[, default, low, high, ...])  | `length` finite numbers, each optionally bounded.                                |
| [`whole`](_autosummary/looks.params.html.md#looks.params.whole)(name[, default, low, high])                | A whole number (`8.0` is fine, `7.9` and `True` are not).                        |
| [`with_defaults`](_autosummary/looks.params.html.md#looks.params.with_defaults)(effect, params, \*[, schemas])     | The parameters with every declared default filled in; the input is untouched.    |

### Classes

| [`Param`](_autosummary/looks.params.html.md#looks.params.Param)(name, accepts, expects[, default, ...])   | One named parameter: how to recognise a valid value, and what omitted means.   |
|--------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|

### Exceptions

| [`ParamError`](_autosummary/looks.params.html.md#looks.params.ParamError)   | Parameters no implementation of an effect could honour.   |
|---------------------------------------------------------------|-----------------------------------------------------------|

### looks.params.COLORBALANCE_ZONES *= {'highlights': 'h', 'midtones': 'm', 'shadows': 's'}*

`colorbalance` tonal zones, keyed to the letter its options end in.

### looks.params.CURVES_CHANNELS *= ('all', 'red', 'green', 'blue')*

`looks` channel names to ffmpeg `curves` option names.

### looks.params.DEPTH_CARRIED_FORMATS *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)* *= frozenset({'0bgr', '0rgb', 'abgr', 'argb', 'bgr0', 'bgr24', 'bgr48be', 'bgr48le', 'bgra', 'bgra64be', 'bgra64le', 'gbrap', 'gbrap16be', 'gbrap16le', 'gbrapf32be', 'gbrapf32le', 'gbrp', 'gbrp10be', 'gbrp10le', 'gbrp12be', 'gbrp12le', 'gbrp16be', 'gbrp16le', 'gbrp9be', 'gbrp9le', 'gbrpf32be', 'gbrpf32le', 'gray', 'gray10be', 'gray10le', 'gray12be', 'gray12le', 'gray16be', 'gray16le', 'gray9be', 'gray9le', 'grayf32be', 'grayf32le', 'nv12', 'nv16', 'nv21', 'nv24', 'p010be', 'p010le', 'p012be', 'p012le', 'p016be', 'p016le', 'p210be', 'p210le', 'p216be', 'p216le', 'p410be', 'p410le', 'p416be', 'p416le', 'rgb0', 'rgb24', 'rgb48be', 'rgb48le', 'rgba', 'rgba64be', 'rgba64le', 'uyvy422', 'x2bgr10le', 'x2rgb10le', 'ya16be', 'ya16le', 'ya8', 'yuv411p', 'yuv420p', 'yuv420p10be', 'yuv420p10le', 'yuv420p12be', 'yuv420p12le', 'yuv420p16be', 'yuv420p16le', 'yuv420p9be', 'yuv420p9le', 'yuv422p', 'yuv422p10be', 'yuv422p10le', 'yuv422p12be', 'yuv422p12le', 'yuv422p16be', 'yuv422p16le', 'yuv440p', 'yuv444p', 'yuv444p10be', 'yuv444p10le', 'yuv444p12be', 'yuv444p12le', 'yuv444p16be', 'yuv444p16le', 'yuv444p9be', 'yuv444p9le', 'yuva420p', 'yuva444p', 'yuva444p16be', 'yuva444p16le', 'yuvj411p', 'yuvj420p', 'yuvj422p', 'yuvj444p', 'yuyv422'})*

Formats whose bit depth survives a step registered with `keeps_depth`
(`EffectRegistry.register`), so `compile_look` may carry the clip’s
format past such a step for the depth checks (issue #52). Measured on 6.1
and 9.0, every keeper on every `CURVES_DEPTH` format: these 18 are
the exceptions, all RAISED to 16 bits by some keeper (`unsharp` takes
every 14-bit format there, `lutyuv` the 10- and 12-bit alpha ones, `geq`
`gbrap12`), and a carried check would refuse what ffmpeg accepts.

### looks.params.DFLT_GRAIN_SEED *= 0*

Pinned rather than ffmpeg’s own default, for portability across builds.
Note `0` is a different picture from an unseeded `noise`.

### looks.params.DFLT_HALATION_TINT *= (1.0, 0.35, 0.2)*

film halation is the red layer scattering back off the base.

* **Type:**
  Red-orange

### looks.params.DFLT_INTERP *= 'tetrahedral'*

`lut3d`’s interpolation. `posterize` after it needs `nearest`; that is
the caller’s choice, so the default is the filter’s own.

### looks.params.DFLT_RIPPLE_AMPLITUDE *= 0.017578125*

The ripple warp (issue #49), normalised so one look reads the same at any
size. The values are the 2026-10-27 production’s, judged on a contact sheet
at 1024x576: 18 px of horizontal wander, harmonics of 86 and 33 px, and a
bloom of 0.55 at the peak.
Peak horizontal displacement, as a fraction of the frame’s width.

### looks.params.DFLT_RIPPLE_BLOOM *= 0.55*

Peak weight of the blurred, brightened copy mixed in at the middle.

### looks.params.DFLT_RIPPLE_WAVELENGTHS *= (0.14930555555555555, 0.057291666666666664)*

The two ripple harmonics’ wavelengths, as fractions of the frame’s height.

### looks.params.DFLT_VIGNETTE_ANGLE *= 0.6283185307179586*

Vignette half-angle, radians.

### looks.params.DFLT_WEAVE_AMPLITUDE *= 2*

Gate-weave wander, in pixels either side of centre.

### looks.params.DFLT_WEAVE_FREQUENCY *= (3.44, 2.33)*

Horizontal and vertical wander, Hz. Incommensurate so the path never loops
visibly: the production’s `n*0.9` and `n*0.61` rad/frame, at 24 fps.

### looks.params.EFFECT_PARAMS *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Param](_autosummary/looks.params.html.md#looks.params.Param)]]* *= {'blur': {'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1024]', default=2, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'colorbalance': {'highlights': Param(name='highlights', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>), 'midtones': Param(name='midtones', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>), 'preserve_lightness': Param(name='preserve_lightness', accepts=<function flag.<locals>.<lambda>>, expects='must be True or False', default=False, kind='flag', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'shadows': Param(name='shadows', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>)}, 'contrast': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'curves': {'all': Param(name='all', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'blue': Param(name='blue', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'green': Param(name='green', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'red': Param(name='red', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>)}, 'fill': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'fit': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'flatten': {'planes': Param(name='planes', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 15]', default=7, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'range': Param(name='range', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.05, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'spatial': Param(name='spatial', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 512]', default=60, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'gamma': {'gamma': Param(name='gamma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'gate_weave': {'amplitude': Param(name='amplitude', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, inf]', default=2, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'frequency': Param(name='frequency', accepts=<function vector.<locals>.<lambda>>, expects='must be 2 numbers, each in [0, inf]', default=(3.44, 2.33), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='2 finite numbers', fits_format=<function Param.<lambda>>)}, 'gradient_map': {'contrast': Param(name='contrast', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'interp': Param(name='interp', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism']", default='tetrahedral', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'lift': Param(name='lift', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'size': Param(name='size', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [2, 129]', default=33, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'stops': Param(name='stops', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'title': Param(name='title', accepts=<function text.<locals>.<lambda>>, expects='must be a string', default='looks_gradient_map', kind='text', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'grain': {'seed': Param(name='seed', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 2147483647]', default=0, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'strength': Param(name='strength', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 100]', default=8, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>)}, 'halation': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.5, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, 1024], as written to six decimals', default=24.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'threshold': Param(name='threshold', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.78, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'tint': Param(name='tint', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [0, inf]', default=(1.0, 0.35, 0.2), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>)}, 'levels': {'black': Param(name='black', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-1, 1]', default=0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'white': Param(name='white', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-1, 1]', default=1, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'lut3d': {'cube': Param(name='cube', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'interp': Param(name='interp', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism']", default='tetrahedral', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'motion': {'fps': Param(name='fps', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'keyframes': Param(name='keyframes', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'output': Param(name='output', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'oversample': Param(name='oversample', accepts=<function <lambda>>, expects="must be 'auto' or a whole number in [1, inf]", default=<object object>, kind='oversample', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'posterize': {'levels': Param(name='levels', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [2, 256]', default=8, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>)}, 'region': {'cell': Param(name='cell', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [1, 1024]', default=18, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'max_gap_s': Param(name='max_gap_s', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=0.25, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'min_size': Param(name='min_size', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'mode': Param(name='mode', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['pixelate', 'blur', 'fill']", default='pixelate', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'pad': Param(name='pad', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'regions': Param(name='regions', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=12.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'union_s': Param(name='union_s', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'ripple': {'amplitude': Param(name='amplitude', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=0.017578125, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'bloom': Param(name='bloom', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.55, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'duration_s': Param(name='duration_s', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'start_s': Param(name='start_s', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'wavelengths': Param(name='wavelengths', accepts=<function vector.<locals>.<lambda>>, expects='must be 2 numbers, each in (0, inf]', default=(0.14930555555555555, 0.057291666666666664), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='2 finite numbers', fits_format=<function Param.<lambda>>)}, 'saturation': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'sharpen': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-2, 5]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'stretch': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'vignette': {'angle': Param(name='angle', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, 1.5707963267948966], as written to six decimals', default=0.6283185307179586, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}}*

Effect -> its parameters. Geometry’s `target`, `gradient_map`’s `size`
and `title`, and `motion`’s keyframes have their defaults (or refusals)
where the value is built: `looks.geometry`, `looks.lut`, `looks.motion`.

### looks.params.INTERP_MODES *= ('nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism')*

`lut3d`’s `interp` values.

### looks.params.MAX_BLUR_SIGMA *= 1024*

`gblur` refuses a larger sigma (“Result too large”; 9.0 and 6.1).

### looks.params.MAX_CUBE_SIZE *= 129*

The largest `.cube` grid worth asking for (size\*\*3 entries; ffmpeg’s own
limit is 256). The default and the title belong to `looks.lut`.

### looks.params.MAX_FLATTEN_SPATIAL *= 512*

sigmaS 0..512, sigmaR 0..1, planes a 4-bit mask.

* **Type:**
  `bilateral`’s ranges

### looks.params.MAX_GRAIN_SEED *= 2147483647*

`noise`’s `all_seed` tops out at INT_MAX; its `-1` (a random seed) is
below the range on purpose, since a seed is what makes grain reproducible.

### looks.params.MAX_GRAIN_STRENGTH *= 100*

`noise`’s `alls` range is 0..100.

### looks.params.MAX_POSTERIZE_LEVELS *= 256*

One code value per level on an 8-bit channel; more levels than that is the
identity, and an absurd count only makes a huge expression.

### looks.params.MAX_VIGNETTE_ANGLE *= 1.5707963267948966*

`vignette` clips its angle to [0, PI/2] instead of refusing, so a larger
one would compile to a picture nobody asked for.

### looks.params.NO_DEFAULT *= <object object>*

A parameter with no default is left absent when omitted.

### looks.params.PARAM_HINTS *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)], [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= {('grain', 'temporal'): "there is no 'temporal' switch: grain is always re-drawn per frame, because static noise reads as dirt on the lens, not as grain"}*

A refused key that deserves more than “unknown parameter”.

### *class* looks.params.Param(name, accepts, expects, default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One named parameter: how to recognise a valid value, and what omitted means.

`accepts` is the strategy; the constructors below ([`real()`](_autosummary/looks.params.html.md#looks.params.real),
[`whole()`](_autosummary/looks.params.html.md#looks.params.whole), [`flag()`](_autosummary/looks.params.html.md#looks.params.flag), [`text()`](_autosummary/looks.params.html.md#looks.params.text), [`vector()`](_autosummary/looks.params.html.md#looks.params.vector), [`curve()`](_autosummary/looks.params.html.md#looks.params.curve),
[`anything()`](_autosummary/looks.params.html.md#looks.params.anything)) cover every kind the registered effects need.

#### fits_format(pix_fmt)

A further check against the pixel format the effect receives, when that
is known: why the value does not fit it, or `None` when it does.

#### is_type()

Is the value of the right TYPE, bounds aside? A wrong type is reported
as one, never as a bound it did not fail.

#### kind *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)* *= 'any'*

What sort of value this is, so a caller (or a test) can select
parameters by it rather than by parsing `expects`.

### *exception* looks.params.ParamError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

Parameters no implementation of an effect could honour.

### looks.params.anything(name, default=<object object>)

A key the effect takes whose shape its compiler owns (a path, a size, a ramp).

### looks.params.as_emitted(value)

A number as the compilers write it into a filter string, read back.

A parameter check compares this, not the value asked for: six decimals are
kept, so two curve x-points `1e-7` apart are written as one point, which
`curves` refuses, and a vignette `angle` of `1e-9` is written `0`.

```pycon
>>> as_emitted(1e-9)
0.0
>>> as_emitted(0.1234567)
0.123457
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### looks.params.check_params(effect, params, \*, schemas={'blur': {'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1024]', default=2, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'colorbalance': {'highlights': Param(name='highlights', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>), 'midtones': Param(name='midtones', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>), 'preserve_lightness': Param(name='preserve_lightness', accepts=<function flag.<locals>.<lambda>>, expects='must be True or False', default=False, kind='flag', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'shadows': Param(name='shadows', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>)}, 'contrast': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'curves': {'all': Param(name='all', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'blue': Param(name='blue', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'green': Param(name='green', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'red': Param(name='red', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>)}, 'fill': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'fit': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'flatten': {'planes': Param(name='planes', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 15]', default=7, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'range': Param(name='range', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.05, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'spatial': Param(name='spatial', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 512]', default=60, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'gamma': {'gamma': Param(name='gamma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'gate_weave': {'amplitude': Param(name='amplitude', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, inf]', default=2, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'frequency': Param(name='frequency', accepts=<function vector.<locals>.<lambda>>, expects='must be 2 numbers, each in [0, inf]', default=(3.44, 2.33), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='2 finite numbers', fits_format=<function Param.<lambda>>)}, 'gradient_map': {'contrast': Param(name='contrast', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'interp': Param(name='interp', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism']", default='tetrahedral', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'lift': Param(name='lift', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'size': Param(name='size', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [2, 129]', default=33, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'stops': Param(name='stops', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'title': Param(name='title', accepts=<function text.<locals>.<lambda>>, expects='must be a string', default='looks_gradient_map', kind='text', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'grain': {'seed': Param(name='seed', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 2147483647]', default=0, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'strength': Param(name='strength', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 100]', default=8, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>)}, 'halation': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.5, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, 1024], as written to six decimals', default=24.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'threshold': Param(name='threshold', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.78, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'tint': Param(name='tint', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [0, inf]', default=(1.0, 0.35, 0.2), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>)}, 'levels': {'black': Param(name='black', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-1, 1]', default=0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'white': Param(name='white', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-1, 1]', default=1, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'lut3d': {'cube': Param(name='cube', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'interp': Param(name='interp', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism']", default='tetrahedral', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'motion': {'fps': Param(name='fps', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'keyframes': Param(name='keyframes', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'output': Param(name='output', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'oversample': Param(name='oversample', accepts=<function <lambda>>, expects="must be 'auto' or a whole number in [1, inf]", default=<object object>, kind='oversample', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'posterize': {'levels': Param(name='levels', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [2, 256]', default=8, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>)}, 'region': {'cell': Param(name='cell', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [1, 1024]', default=18, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'max_gap_s': Param(name='max_gap_s', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=0.25, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'min_size': Param(name='min_size', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'mode': Param(name='mode', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['pixelate', 'blur', 'fill']", default='pixelate', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'pad': Param(name='pad', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'regions': Param(name='regions', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=12.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'union_s': Param(name='union_s', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'ripple': {'amplitude': Param(name='amplitude', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=0.017578125, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'bloom': Param(name='bloom', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.55, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'duration_s': Param(name='duration_s', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'start_s': Param(name='start_s', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'wavelengths': Param(name='wavelengths', accepts=<function vector.<locals>.<lambda>>, expects='must be 2 numbers, each in (0, inf]', default=(0.14930555555555555, 0.057291666666666664), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='2 finite numbers', fits_format=<function Param.<lambda>>)}, 'saturation': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'sharpen': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-2, 5]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'stretch': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'vignette': {'angle': Param(name='angle', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, 1.5707963267948966], as written to six decimals', default=0.6283185307179586, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}}, pix_fmt=None)

Refuse an unknown key or a value the effect could not honour.

An effect with no schema is not checked. Only present keys are checked:
an absent one takes its declared default, so a check never has a second
copy of it.

`pix_fmt` is the pixel format the effect receives, or one of the same
bit depth, when the caller knows it; a parameter that depends on it (a
`curves` x-point, issue #33) is checked against it too. `None` checks
only what holds for every format.

```pycon
>>> check_params("curves", {"all": [(0, 0), (0.5, 0.5), (0.501, 1)]})
>>> check_params("curves", {"all": [(0, 0), (0.5, 0.5), (0.501, 1)]}, pix_fmt="rgb24")
Traceback (most recent call last):
...
looks.params.ParamError: curves: all: x-points 0.5 and 0.501 fall in one code value of rgb24 (8-bit), which curves refuses
```

* **Raises:**
  [**ParamError**](_autosummary/looks.params.html.md#looks.params.ParamError) – Naming the effect, the key and what it expects.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.params.choice(name, options, default=<object object>)

One of a closed set of strings (an ffmpeg option’s enum).

### looks.params.curve(name)

At least two `(x, y)` points in 0..1 with x strictly increasing.

Checked as emitted: x-points closer than the six decimals the compiler
writes become one point, and `curves` refuses the curve. An empty value
is accepted, because the compiler skips an empty channel too. Given the
pixel format the effect receives, x-points are also refused where
`curves` would truncate two of them to one code value of it.

### looks.params.flag(name, default=<object object>)

A bool, not truthiness: `"false"` would otherwise be true.

### looks.params.is_whole(value)

A number ffmpeg can take as an integer option without it being changed.

`8.0` is accepted, deliberately: it is emitted as `8`, the picture asked
for. `7.9` (emitted `7`), `True` (emitted `1`) and `"8"` are not.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.params.real(name, default=<object object>, \*, low=None, high=None, low_open=False, emitted=False)

A finite number, optionally bounded. `emitted` bounds it as written.

### looks.params.text(name, default=<object object>)

A free-text parameter: must be a string.

### looks.params.vector(name, length, default=<object object>, \*, low=None, high=None, low_open=False)

`length` finite numbers, each optionally bounded.

### looks.params.whole(name, default=<object object>, \*, low=None, high=None)

A whole number (`8.0` is fine, `7.9` and `True` are not).

### looks.params.with_defaults(effect, params, \*, schemas={'blur': {'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1024]', default=2, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'colorbalance': {'highlights': Param(name='highlights', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>), 'midtones': Param(name='midtones', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>), 'preserve_lightness': Param(name='preserve_lightness', accepts=<function flag.<locals>.<lambda>>, expects='must be True or False', default=False, kind='flag', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'shadows': Param(name='shadows', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [-1, 1]', default=(0, 0, 0), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>)}, 'contrast': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'curves': {'all': Param(name='all', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'blue': Param(name='blue', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'green': Param(name='green', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>), 'red': Param(name='red', accepts=<function curve.<locals>.accepts>, expects='must be at least two (x, y) points in 0..1 with x strictly increasing at six decimals', default=<object object>, kind='curve', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function \_curve_collision>)}, 'fill': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'fit': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'flatten': {'planes': Param(name='planes', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 15]', default=7, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'range': Param(name='range', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.05, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'spatial': Param(name='spatial', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 512]', default=60, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'gamma': {'gamma': Param(name='gamma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'gate_weave': {'amplitude': Param(name='amplitude', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, inf]', default=2, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'frequency': Param(name='frequency', accepts=<function vector.<locals>.<lambda>>, expects='must be 2 numbers, each in [0, inf]', default=(3.44, 2.33), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='2 finite numbers', fits_format=<function Param.<lambda>>)}, 'gradient_map': {'contrast': Param(name='contrast', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'interp': Param(name='interp', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism']", default='tetrahedral', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'lift': Param(name='lift', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'size': Param(name='size', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [2, 129]', default=33, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'stops': Param(name='stops', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'title': Param(name='title', accepts=<function text.<locals>.<lambda>>, expects='must be a string', default='looks_gradient_map', kind='text', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'grain': {'seed': Param(name='seed', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 2147483647]', default=0, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'strength': Param(name='strength', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [0, 100]', default=8, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>)}, 'halation': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.5, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, 1024], as written to six decimals', default=24.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'threshold': Param(name='threshold', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.78, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'tint': Param(name='tint', accepts=<function vector.<locals>.<lambda>>, expects='must be 3 numbers, each in [0, inf]', default=(1.0, 0.35, 0.2), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='3 finite numbers', fits_format=<function Param.<lambda>>)}, 'levels': {'black': Param(name='black', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-1, 1]', default=0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'white': Param(name='white', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-1, 1]', default=1, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'lut3d': {'cube': Param(name='cube', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'interp': Param(name='interp', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['nearest', 'trilinear', 'tetrahedral', 'pyramid', 'prism']", default='tetrahedral', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'motion': {'fps': Param(name='fps', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'keyframes': Param(name='keyframes', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'output': Param(name='output', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'oversample': Param(name='oversample', accepts=<function <lambda>>, expects="must be 'auto' or a whole number in [1, inf]", default=<object object>, kind='oversample', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'posterize': {'levels': Param(name='levels', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [2, 256]', default=8, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>)}, 'region': {'cell': Param(name='cell', accepts=<function whole.<locals>.<lambda>>, expects='must be a whole number in [1, 1024]', default=18, kind='whole', is_type=<function is_whole>, type_expects='a whole number', fits_format=<function Param.<lambda>>), 'max_gap_s': Param(name='max_gap_s', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=0.25, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'min_size': Param(name='min_size', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'mode': Param(name='mode', accepts=<function choice.<locals>.<lambda>>, expects="must be one of ['pixelate', 'blur', 'fill']", default='pixelate', kind='choice', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'pad': Param(name='pad', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'regions': Param(name='regions', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>), 'sigma': Param(name='sigma', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=12.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'union_s': Param(name='union_s', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=0.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'ripple': {'amplitude': Param(name='amplitude', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=0.017578125, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'bloom': Param(name='bloom', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [0, 1]', default=0.55, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'duration_s': Param(name='duration_s', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, inf]', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'start_s': Param(name='start_s', accepts=<function real.<locals>.<lambda>>, expects='must not be negative', default=<object object>, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>), 'wavelengths': Param(name='wavelengths', accepts=<function vector.<locals>.<lambda>>, expects='must be 2 numbers, each in (0, inf]', default=(0.14930555555555555, 0.057291666666666664), kind='vector', is_type=<function vector.<locals>.<lambda>>, type_expects='2 finite numbers', fits_format=<function Param.<lambda>>)}, 'saturation': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-inf, inf]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'sharpen': {'amount': Param(name='amount', accepts=<function real.<locals>.<lambda>>, expects='must be a number in [-2, 5]', default=1.0, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}, 'stretch': {'target': Param(name='target', accepts=<function anything.<locals>.<lambda>>, expects='', default=<object object>, kind='any', is_type=<function Param.<lambda>>, type_expects='', fits_format=<function Param.<lambda>>)}, 'vignette': {'angle': Param(name='angle', accepts=<function real.<locals>.<lambda>>, expects='must be a number in (0, 1.5707963267948966], as written to six decimals', default=0.6283185307179586, kind='real', is_type=<function \_is_real>, type_expects='a finite number', fits_format=<function Param.<lambda>>)}})

The parameters with every declared default filled in; the input is untouched.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)


# _autosummary/looks.pipe.html.md

# looks.pipe

A plan that mixes backends, as a pipe — emitted as data, never spawned.

Some effects are filters and some are Python over raw frames. A plan holding
both cannot be one ffmpeg process, so it becomes a **pipe**: ffmpeg decodes and
filters, hands raw frames to a Python operation, and a second ffmpeg reads those
frames back and filters again.

This module produces that arrangement **as data** — argv lists a caller can run.
`looks` does not run it, and structurally cannot: `looks._run` refuses any argv
whose outputs are not `-f null -`, and both halves emitted here are refused by
it. That is asserted rather than assumed, because “we simply do not call it” is
a convention and a refusal is a mechanism.

### What is deliberately not emitted

**The codec, the container, the output path.** The encoder half stops at its
input contract and its filter chain. Encode settings are a delivery decision the
host owns — `muvid` pins `-video_track_timescale` for concat compatibility, and
a package that grew opinions about `-c:v` would be the second muvid. It also
means no module here contains an encoder spelling, which the package’s own AST
perimeter scan enforces on every run.

### The fold, and the one place it is dangerous

Adjacent same-backend steps merge into one filter chain, and a filter run
*next to* a frame operation does not get its own process — it rides in the
`-vf` of the ffmpeg that already exists to feed or drain the pipe. That is what
makes a chain like Que Calor’s one (decoder, encoder) pair rather than three
processes.

Folding into the **decoder** half is always safe: it reads a container and
inherits the host’s filter timeline. Folding into the **encoder** half is not,
and this is rule 27:

> The encoder half reads `-f rawvideo`, which carries no timestamps at all.
> Its filter timeline restarts at 0.

So a step gated to “4 s to 5 s” fires on source frames 40-50 unfolded and on
**nothing at all** folded — exit 0, empty stderr, and a look that silently never
appears. Reproduced, and reproduced again with the rebase applied, which
restores a frame-for-frame identical result.

`looks` therefore **rebases what it can and refuses what it cannot**:

- A span carried structurally on `at` is one subtraction,
  and `looks` owns every expression it generates, so the rebase is exact.
- An `enable=` baked into a filter string by someone else is an arbitrary ffmpeg
  expression. Rewriting it would mean surgery on a grammar with no way to check
  the result, so it is refused by name.

And an undeclared origin is refused rather than assumed to be 0 — see
[`origin_s`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec.origin_s), which is where that fact lives.

### Module Attributes

| [`DFLT_PIPE_PIX_FMT`](_autosummary/looks.pipe.html.md#looks.pipe.DFLT_PIPE_PIX_FMT)    | it is what the frame kernels in this ecosystem already speak, and packing means a frame is one contiguous `width * height * 3` read with no plane arithmetic.   |
|-----------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`PIPE_BYTES_PER_PIXEL`](_autosummary/looks.pipe.html.md#looks.pipe.PIPE_BYTES_PER_PIXEL) | Bytes per pixel, by raw pixel format.                                                                                                                           |

### Functions

| [`describe`](_autosummary/looks.pipe.html.md#looks.pipe.describe)(arranged)                           | The arrangement as a few lines — what will run, and what it costs.     |
|-----------------------------------------------------------------------------------------------|------------------------------------------------------------------------|
| [`pipe_plan`](_autosummary/looks.pipe.html.md#looks.pipe.pipe_plan)(plan, \*, source[, clip, pix_fmt]) | Arrange a compiled plan as processes — emitted as data, never started. |
| [`piped_size`](_autosummary/looks.pipe.html.md#looks.pipe.piped_size)(clip, folded)                     | The frame size the decoder actually emits, after the folded chain.     |
| [`runs`](_autosummary/looks.pipe.html.md#looks.pipe.runs)(plan)                                   | Maximal runs of consecutive steps sharing a backend.                   |

### Classes

| [`FilterSegment`](_autosummary/looks.pipe.html.md#looks.pipe.FilterSegment)(vf)                              | A run of ffmpeg steps with no frame operation in it: one `-vf`.   |
|-------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|
| [`FrameSegment`](_autosummary/looks.pipe.html.md#looks.pipe.FrameSegment)(op, decode, encode, pix_fmt, ...) | One ffmpeg → Python → ffmpeg segment.                             |
| [`PipePlan`](_autosummary/looks.pipe.html.md#looks.pipe.PipePlan)(segments, boundaries[, source])       | The whole arrangement, as data.                                   |

### Exceptions

| [`PipeError`](_autosummary/looks.pipe.html.md#looks.pipe.PipeError)   | A plan that cannot be arranged as a pipe, or not safely.   |
|--------------------------------------------------------------|------------------------------------------------------------|

### looks.pipe.DFLT_PIPE_PIX_FMT *= 'bgr24'*

it is what the
frame kernels in this ecosystem already speak, and packing means a frame is
one contiguous `width * height * 3` read with no plane arithmetic.

* **Type:**
  The raw pixel format the pipe carries. Packed 8-bit BGR

### *class* looks.pipe.FilterSegment(vf)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A run of ffmpeg steps with no frame operation in it: one `-vf`.

#### to_dict()

The stage as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* looks.pipe.FrameSegment(op, decode, encode, pix_fmt, width, height, rate, params=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One ffmpeg → Python → ffmpeg segment.

Both argv are input-and-filter only. The caller appends its own encode
settings and destination to `encode`.

#### *property* frame_bytes *: [int](https://docs.python.org/3/builtins/functions.html#int)*

How many bytes one frame occupies on the pipe.

rawvideo has no header, so a consumer that guesses this reads a sheared
picture rather than an error.

#### to_dict()

The stage as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.pipe.PIPE_BYTES_PER_PIXEL *= {'abgr': 4, 'argb': 4, 'bgr24': 3, 'bgra': 4, 'gray': 1, 'rgb24': 3, 'rgba': 4}*

Bytes per pixel, by raw pixel format. A consumer sizes its reads from the
plan rather than from a constant it happens to agree on — rawvideo has no
header, so a wrong stride is a silently sheared picture rather than an error.
Only packed 8-bit formats are listed: a planar or higher-depth format has no
single bytes-per-pixel, so it is refused rather than approximated.

### *exception* looks.pipe.PipeError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A plan that cannot be arranged as a pipe, or not safely.

### *class* looks.pipe.PipePlan(segments, boundaries, source=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The whole arrangement, as data.

`boundaries` is the number of raw-frame crossings, which is the number
that costs — each one is a full decode and re-encode. It is reported after
folding, because counting runs before folding overstates it.

#### to_dict()

The whole pipe as a JSON-serialisable dict (`looks.pipe/v1`).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.pipe.describe(arranged)

The arrangement as a few lines — what will run, and what it costs.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.pipe.pipe_plan(plan, `*`, source, clip=None, pix_fmt='bgr24')

Arrange a compiled plan as processes — emitted as data, never started.

* **Parameters:**
  * **source** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – What the first decoder reads. Passed through verbatim; `looks`
    does not open it.
  * **clip** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ClipSpec`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec)]) – The clip the plan was compiled against. Defaults to the plan’s own.
* **Raises:**
  [**PipeError**](_autosummary/looks.pipe.html.md#looks.pipe.PipeError) – If the plan needs a raw-frame boundary and cannot be arranged
      safely across it — an undeclared time origin under a gated step, or
      a gate baked into a filter string.
* **Return type:**
  [`PipePlan`](_autosummary/looks.pipe.html.md#looks.pipe.PipePlan)

### Examples

A plan of pure ffmpeg steps is one segment and costs no boundary. The
plan is built here by hand rather than compiled, so the example needs no
ffmpeg — a doctest that needs a binary is a doctest CI does not run.

```pycon
>>> from looks.licence import Tier, terms_for
>>> from looks.spec import ImplRef, LookPlan, Step
>>> impl = ImplRef(effect='blur', impl='blur.ffmpeg.gblur',
...                backend='ffmpeg', terms=terms_for('ffmpeg')[0])
>>> plan = LookPlan(steps=(Step(effect='blur', impl=impl,
...     tier=Tier.COPYLEFT_TOOL, payload={'filter': 'gblur=sigma=2'}),))
>>> arranged = pipe_plan(plan, source='in.mp4')
>>> len(arranged), arranged.boundaries
(1, 0)
```

### looks.pipe.piped_size(clip, folded)

The frame size the decoder actually emits, after the folded chain.

An effect that changes the frame’s geometry declares `out_size` in its
payload. That is a **contract**, not decoration: rawvideo has no header, so
the size a consumer reads has to come from the plan, and an implementation
that resizes without saying so makes the declared stride a lie.

```pycon
>>> from looks.spec import ClipSpec
>>> piped_size(ClipSpec(width=640, height=480, fps=10), [])
(640, 480)
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]

### looks.pipe.runs(plan)

Maximal runs of consecutive steps sharing a backend.

The first thing the fold needs, and worth its own name because “how many
processes does this plan cost” is answered from it.

```pycon
>>> from looks.spec import LookPlan
>>> runs(LookPlan())
()
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Step`](_autosummary/looks.spec.html.md#looks.spec.Step), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]], [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]


# _autosummary/looks.region.html.md

# looks.region

A tracked region, compiled to a per-frame condition: the data half of `region`.

The caller holds per-frame boxes (from pose or face landmarks, say); this module
turns them into one ffmpeg expression, true where a pixel is inside the box
that is active at time `T`. It detects nothing and knows no filter but the
expression vocabulary.

A box is `(t, x, y, w, h)`: seconds, then the box as fractions of the frame,
top-left origin (the convention of [`looks.motion`](_autosummary/looks.motion.html.md#module-looks.motion)). Four rules, all of
them fail-closed, because a missed detection must not unmask a frame:

- **padding** grows each box on every side; **min_size** is a floor on its
  width and height;
- **union**: a box covers the bounding box of every sample within `union_s`
  of it, so a frame whose own detection is missing or small is still covered
  by its neighbours’;
- a sample holds until the next one, but never longer than `max_gap_s`;
- anywhere no sample holds (before the first, after the last, inside a longer
  gap) the **whole frame** is the region.

```pycon
>>> sched = region_schedule([(0, .1, .1, .2, .2), (1, .5, .5, .2, .2)], max_gap_s=2)
>>> [(a, b) for a, b, _ in sched]
[(0.0, 1.0), (1.0, 3.0)]
>>> region_condition(sched)
'if(lt(T,1),if(lt(T,0),1,gte(X,0.1*W)*lt(X,0.3*W)*gte(Y,0.1*H)*lt(Y,0.3*H)),if(lt(T,3),gte(X,0.5*W)*lt(X,0.7*W)*gte(Y,0.5*H)*lt(Y,0.7*H),1))'
```

### Module Attributes

| [`WHOLE_FRAME`](_autosummary/looks.region.html.md#looks.region.WHOLE_FRAME)   | The whole frame, as a box.   |
|----------------------------------------------------------------|------------------------------|

### Functions

| [`region_condition`](_autosummary/looks.region.html.md#looks.region.region_condition)(schedule)                         | An expression of `T`, `X`, `Y`, `W`, `H`: 1 inside the active box.       |
|-----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`region_schedule`](_autosummary/looks.region.html.md#looks.region.region_schedule)(regions, \*[, pad, min_size, ...]) | `(start, end, (x0, y0, x1, y1))` per sample, boxes clipped to the frame. |

### Exceptions

| [`RegionError`](_autosummary/looks.region.html.md#looks.region.RegionError)   | The region data cannot be honoured.   |
|----------------------------------------------------------------|---------------------------------------|

### *exception* looks.region.RegionError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

The region data cannot be honoured.

### looks.region.WHOLE_FRAME *= (0.0, 0.0, 1.0, 1.0)*

The whole frame, as a box.

### looks.region.region_condition(schedule)

An expression of `T`, `X`, `Y`, `W`, `H`: 1 inside the active box.

A balanced `if` tree over the schedule’s boundaries (depth `log2 n`,
inside ffmpeg’s expression nesting limit however many frames), with `1`
(the whole frame) wherever no sample holds.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.region.region_schedule(regions, `*`, pad=0.0, min_size=0.0, union_s=0.0, max_gap_s=0.25)

`(start, end, (x0, y0, x1, y1))` per sample, boxes clipped to the frame.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]]]


# _autosummary/looks.registry.html.md

# looks.registry

Which implementations exist, and how to reach the code behind a plan.

A [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan) holds no live callables — that is the whole
reason it can be serialised, diffed and hashed. The consequence is that
something has to turn a stored plan back into runnable work, and a stored plan
names its implementation by **key**. This module is what those keys point at.

\*\*A payload names a registry key and never a `module:attr` import path.\*\* A
plan is a document, documents arrive from places, and a document that can name
`os:system` is a remote-code-execution primitive wearing a schema tag. So the
only names that resolve are ones this process registered.

### A hand-rolled dict, declared as a deviation rather than discovered as one

The federation’s plugin pattern is `xdol.Registry`, and this is not it.
`xdol` depends on `dol`, and this package’s first non-negotiable is a
`pyproject.toml` declaring nothing but stdlib. So the *semantics* are adopted
— error on conflict, a reserved `tags` field — without the import. The
deviation is not novel: `burns.RENDER_BACKENDS` and `muvid.visualize._VISUALS`
are both plain dicts for the same reason. A consumer that wants tag search can
mirror this mapping into an `xdol.Registry` in one line.

### What is refused at registration, and why there

Two things, both of which would otherwise surface much later as a confusing
*absence*:

- **A duplicate implementation key.** Last-write-wins would silently change
  which code a stored plan resolves to, which is the one failure a
  content-addressed plan hash exists to prevent.
- **An ffmpeg implementation naming a filter that does not exist.** A typo
  makes [`select_impl()`](_autosummary/looks.spec.html.md#looks.spec.select_impl) drop the candidate on a set-inclusion
  test and report “no implementation available” — a refusal whose message
  points nowhere near the cause. This is D-2’s lesson applied one layer up:
  `needs_gpl` raises on an unrecognised filter rather than reporting it
  clean, and so does this.

A tier is **not** checked here. The registry records what exists; a
[`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy) refuses at selection. Registering a GPL
implementation is legitimate and necessary — refusing it at registration would
mean a caller with a GPL ceiling could not use one either.

### Module Attributes

| [`Compiler`](_autosummary/looks.registry.html.md#looks.registry.Compiler)   | What a compiler is handed and what it must return.                       |
|-------------------------------------------------------------|--------------------------------------------------------------------------|
| [`CostFn`](_autosummary/looks.registry.html.md#looks.registry.CostFn)     | What a cost estimator returns.                                           |
| [`KEY_SHAPE`](_autosummary/looks.registry.html.md#looks.registry.KEY_SHAPE)  | The shape an implementation key must have, in words, for error messages. |
| [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY)   | The registry the compiler uses when not given another.                   |

### Functions

| [`effects`](_autosummary/looks.registry.html.md#looks.registry.effects)()                                   | Every effect [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY) can serve.             |
|----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| [`get_compiler`](_autosummary/looks.registry.html.md#looks.registry.get_compiler)(key)                           | The code behind a key, from [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY).        |
| [`get_impl`](_autosummary/looks.registry.html.md#looks.registry.get_impl)(key)                               | The declaration behind a key, from [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY). |
| [`implementations`](_autosummary/looks.registry.html.md#looks.registry.implementations)(effect)                     | What [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY) has for an effect.             |
| [`register_effect`](_autosummary/looks.registry.html.md#looks.registry.register_effect)(impl, compiler, \*\*kwargs) | Register into [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY).                      |

### Classes

| [`EffectRegistry`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry)([name])   | Effect name to implementations, and implementation key to code.   |
|---------------------------------------------------------------------------|-------------------------------------------------------------------|

### Exceptions

| [`ImplConflict`](_autosummary/looks.registry.html.md#looks.registry.ImplConflict)   | That key is taken.                                                       |
|-----------------------------------------------------------------|--------------------------------------------------------------------------|
| [`RegistryError`](_autosummary/looks.registry.html.md#looks.registry.RegistryError)  | A registration that would make a later refusal point at the wrong thing. |
| [`UnknownImpl`](_autosummary/looks.registry.html.md#looks.registry.UnknownImpl)    | A plan names an implementation this process does not have.               |

### looks.registry.Compiler

What a compiler is handed and what it must return. The payload is
backend-shaped — see [`Step`](_autosummary/looks.spec.html.md#looks.spec.Step) — and must be plain data:
it is about to be hashed and serialised.

alias of `Callable`[[…], [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]

### looks.registry.CostFn

What a cost estimator returns. `None` means **unknown**, never free — the
federation’s rule, and the reason this is a separate callable rather than a
number defaulting to 0.0.

alias of `Callable`[[…], [`float`](https://docs.python.org/3/builtins/functions.html#float) | [`None`](https://docs.python.org/3/builtins/constants.html#None)]

### *class* looks.registry.EffectRegistry(name='looks')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Effect name to implementations, and implementation key to code.

An instance rather than a module global, so a test can build its own and a
consumer can compose several. The module-level functions below delegate to
[`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY), which is the one the compiler uses by default.

### Examples

```pycon
>>> from looks.licence import terms_for
>>> reg = EffectRegistry()
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0],
...                requires_filters=("lut3d",), rgb_only=True)
>>> _ = reg.register(impl, lambda params, **kw: {"filter": "lut3d"})
>>> reg.effects()
('lut3d',)
>>> reg.implementations("lut3d") == (impl,)
True
```

A key is taken once:

```pycon
>>> reg.register(impl, lambda params, **kw: {})
Traceback (most recent call last):
...
looks.registry.ImplConflict: 'lut3d.ffmpeg.default' is already
registered...
```

An unknown effect is an empty tuple, not an error — asking what is
available is not the same as asking for something:

```pycon
>>> reg.implementations("nonesuch")
()
```

#### check_params(effect, params, `*`, pix_fmt=None)

Refuse parameters this registry’s schema for `effect` rejects.

`pix_fmt` is the format the effect receives, when known: see
[`looks.params.check_params()`](_autosummary/looks.params.html.md#looks.params.check_params).

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### compiler(key)

The code behind a key — how a stored plan becomes runnable work.

Defaults are filled in before the code runs, so the params a plan
stores (as asked, defaults absent) are all it needs.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]

#### cost(key)

The cost estimator, or `None` when none was declared.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]]]

#### declare_params(effect, schema)

Declare an effect’s parameters, once: see [`looks.params`](_autosummary/looks.params.html.md#module-looks.params).

The schema belongs to the registry, not to the package, so a registry
with its own implementation of an effect (a different `flatten`, say)
declares that implementation’s keys and is not bound to ours. An effect
with no declaration is not checked.

* **Raises:**
  [**RegistryError**](_autosummary/looks.registry.html.md#looks.registry.RegistryError) – If the effect already has a different schema.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### effects()

Every effect with at least one implementation, sorted.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### has_params(effect)

Has this registry declared a schema for `effect`?

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### impl(key)

The declaration behind a key.

* **Raises:**
  [**UnknownImpl**](_autosummary/looks.registry.html.md#looks.registry.UnknownImpl) – Naming what is available, because the usual cause is a
      plan compiled where a different set was registered.
* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

#### implementations(effect)

Everything registered for an effect, registration order preserved.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### keeps_depth(key)

Was this implementation registered as keeping the arriving bit depth?

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### register(impl, compiler, `*`, cost=None, tags=(), known_filters=None, keeps_depth=False, takes_frame=False)

Record an implementation. Returns it, so this reads well inline.

* **Parameters:**
  * **impl** ([`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)) – What the implementation declares about itself — terms, never
    a tier.
  * **compiler** ([`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]) – `(params, *, clip, env) -> payload`. Must return plain
    data; the payload is hashed.
  * **cost** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]]]) – `(params, *, clip, env) -> float | None` in CPU-seconds.
    Absent means unknown, which is **not** zero.
  * **tags** ([`Sequence`](https://docs.python.org/3/library/typing.html#typing.Sequence)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Reserved for consumer-side search, as `xdol.Registry` has.
    Never read by selection — a tag that changed a refusal would be
    a tier a caller could assert.
  * **known_filters** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)]) – The filter universe to validate against. Defaults to
    the one compiled into this package. Pass a binary’s own set to
    validate against that instead.
  * **keeps_depth** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Does the step hand the next one the bit depth it was
    given, on every format in
    [`looks.params.DEPTH_CARRIED_FORMATS`](_autosummary/looks.params.html.md#looks.params.DEPTH_CARRIED_FORMATS)? Measured, never
    assumed: ffmpeg negotiates formats across the whole chain, and
    `eq`, `vignette` (to 8 bits), `noise` and `halation`’s
    `format` (to 16) do not. `compile_look` carries the clip’s
    format past a step only when this is true, for the checks that
    depend on it (issue #52). False, the default, means “not known
    to”, and costs only a check skipped. Only an ffmpeg step can
    claim it: a frame step hands on whatever the pipe carries.
  * **takes_frame** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Call the compiler with `frame=(width, height)` too, the
    size of the frame that reaches the step (`None` when no clip
    was given)? It differs from the clip’s once an earlier step
    declared an `out_size`. Asked for, not passed to all, so a
    compiler written to the signature above keeps working.
* **Raises:**
  * [**ImplConflict**](_autosummary/looks.registry.html.md#looks.registry.ImplConflict) – If the key is taken.
  * [**RegistryError**](_autosummary/looks.registry.html.md#looks.registry.RegistryError) – If the key is not `<effect>.<backend>.<variant>`,
        an ffmpeg implementation names a filter that does not exist,
        or it declares `rgb_only=False` while naming an RGB-only
        filter.
* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

An ffmpeg implementation’s undeclared `rgb_only` is settled here
from its `requires_filters`, so rule 22 never reads `None` for
one: leaving it out is not a way past the refusal. (Changing a
declared `rgb_only` changes `vf`’s pixels; bump `impl_version`.)

#### tags(key)

The tags of the entry registered under `key`.

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)

#### takes_frame(key)

Was this implementation registered as wanting the arriving frame’s size?

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### with_defaults(effect, params)

`params` with this registry’s declared defaults filled in.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.registry.ImplConflict

Bases: [`RegistryError`](_autosummary/looks.registry.html.md#looks.registry.RegistryError)

That key is taken. Last-write-wins would change what a stored plan runs.

### looks.registry.KEY_SHAPE *= '<effect>.<backend>.<variant>'*

The shape an implementation key must have, in words, for error messages.

### looks.registry.REGISTRY *= EffectRegistry(name='looks', effects=22, implementations=25)*

The registry the compiler uses when not given another.

### *exception* looks.registry.RegistryError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A registration that would make a later refusal point at the wrong thing.

### *exception* looks.registry.UnknownImpl

Bases: [`RegistryError`](_autosummary/looks.registry.html.md#looks.registry.RegistryError)

A plan names an implementation this process does not have.

### looks.registry.effects()

Every effect [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY) can serve.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.registry.get_compiler(key)

The code behind a key, from [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY).

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]

### looks.registry.get_impl(key)

The declaration behind a key, from [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY).

* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

### looks.registry.implementations(effect)

What [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY) has for an effect.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.registry.register_effect(impl, compiler, \*\*kwargs)

Register into [`REGISTRY`](_autosummary/looks.registry.html.md#looks.registry.REGISTRY). See [`EffectRegistry.register()`](_autosummary/looks.registry.html.md#looks.registry.EffectRegistry.register).

* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)


# _autosummary/looks.spec.html.md

# looks.spec

What a stylization *is*, before anything runs. Pure data, no I/O, no registry.

Five types carry the design, and one small one carries the hard part.

- [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect) — one named operation the caller **asks for**. It never says
  which implementation will serve it, and **it carries no licence tier**.
- [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look) — an ordered stack of Effects plus a [`Policy`](_autosummary/looks.licence.html.md#looks.licence.Policy).
  The authoring artifact; the thing you persist, diff and ship.
- [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef) — what an implementation **declares about itself**, including
  its [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms). Not a tier: a tier is derived.
- [`Step`](_autosummary/looks.spec.html.md#looks.spec.Step) and [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan) — the compiled form. A tier appears here
  for the first time, **read** off the selected implementation against a
  resolved environment.
- [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) — a parameter that cannot be known until the clip is measured.

\*\*The load-bearing decision: `Effect` has no tier field.\*\* If a caller could
write `Effect(..., tier=PERMISSIVE)`, the refusal is theatre — the party who
wants the answer to be yes would be asserting it. The tier belongs to the
implementation and the environment, so it can only appear at compile time, which
is also the only moment anything decides what will actually run.

\*\*A `Ref` is pure data, never a callable.\*\* A callable would be evaluated during
resolution, so the *plan* would stay serialisable — but the **Look** is the
artifact, and a Look you cannot write to disk is a local variable, not an asset.
It also destroys diffability (two Looks print `<function <lambda> at 0x...>`)
and any honest cache key.

**The cost unit is CPU-seconds, not dollars**, with `falaw`’s
unknown-is-not-zero arithmetic transposed for its reasons: a sum must be total
to compose, and a headline ratio a human acts on must not fabricate.

Nothing here consults a registry, probes an environment, or opens a file. A Look
authored against a newer plugin set must still load, print and diff in a process
that lacks it — the discipline that lets an old build read a newer document.

```pycon
>>> look = Look(
...     name="que_calor",
...     steps=(
...         Effect(name="flatten", params={"scale": Ref("flatten_scale")}),
...         Effect(name="lut3d", params={"cube": "que_calor.cube"}),
...         Effect(name="posterize", params={"levels": 18}),
...     ),
... )
>>> look.is_resolved
False
>>> resolve(look, {"flatten_scale": 0.75})[0].params["scale"]
0.75
```

### Module Attributes

| [`LOOK_SCHEMA`](_autosummary/looks.spec.html.md#looks.spec.LOOK_SCHEMA)   | Schema tags.                                                            |
|----------------------------------------------------------------|-------------------------------------------------------------------------|
| [`REF_MARKER`](_autosummary/looks.spec.html.md#looks.spec.REF_MARKER)    | The reserved key that marks a deferred parameter in serialised form.    |
| [`EMPTY`](_autosummary/looks.spec.html.md#looks.spec.EMPTY)         | An empty, immutable mapping — the default for every mapping field here. |

### Functions

| [`look_from_dict`](_autosummary/looks.spec.html.md#looks.spec.look_from_dict)(d)                                  | Rebuild a Look.                                                                             |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|
| [`look_hash`](_autosummary/looks.spec.html.md#looks.spec.look_hash)(look)                                    | Structural identity of the authored **intent**.                                             |
| [`look_to_dict`](_autosummary/looks.spec.html.md#looks.spec.look_to_dict)(look)                                 | A JSON-able form of a Look, carrying its schema tag.                                        |
| [`output_key`](_autosummary/looks.spec.html.md#looks.spec.output_key)(plan, source_digest)                    | The content-addressed key of what this plan makes from these bytes.                         |
| [`plan_from_dict`](_autosummary/looks.spec.html.md#looks.spec.plan_from_dict)(d, \*, impls)                       | Rebuild a plan, given the implementations its steps name.                                   |
| [`plan_hash`](_autosummary/looks.spec.html.md#looks.spec.plan_hash)(plan)                                    | Identity of the compiled pipeline — *will this produce the same pixels?*                    |
| [`plan_to_dict`](_autosummary/looks.spec.html.md#looks.spec.plan_to_dict)(plan)                                 | A JSON-able form of a plan, carrying its schema tag.                                        |
| [`resolve`](_autosummary/looks.spec.html.md#looks.spec.resolve)(look[, probe])                             | Replace every [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) from one clip's `probe`. |
| [`resolve_across`](_autosummary/looks.spec.html.md#looks.spec.resolve_across)(look, probes)                       | One resolved Look per probe — N in, N out.                                                  |
| [`select_impl`](_autosummary/looks.spec.html.md#looks.spec.select_impl)(effect, candidates, \*[, policy, ...]) | Choose an implementation for `effect`, or raise saying why not.                             |

### Classes

| [`ClipSpec`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec)(\*, width, height, fps[, ...])            | The clip a plan is compiled **against**.                                   |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)(\*, name[, params, at, impl, backend, ...]) | One named operation the caller asks for.                                   |
| [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)(\*, effect, impl, backend, terms[, ...])   | What an implementation declares about itself — **terms, never a tier**.    |
| [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)(\*[, steps, name, policy, order, ...])        | An ordered stack of Effects plus a policy.                                 |
| [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan)(\*[, steps, clip, env, look_name, ...])   | The compiled pipeline: what will run, against which clip and which binary. |
| [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref)(key[, default])                                | A parameter that cannot be known until the clip is measured.               |
| [`Span`](_autosummary/looks.spec.html.md#looks.spec.Span)([start, end])                                 | Seconds, relative to frame 0 **as the host's decoder will see it**.        |
| [`Step`](_autosummary/looks.spec.html.md#looks.spec.Step)(\*, effect, impl, tier[, params, at, ...])    | One compiled operation.                                                    |
| [`Target`](_autosummary/looks.spec.html.md#looks.spec.Target)(\*values)                                   | What a Look's parameters resolve **against** — RULE N.                     |

### Exceptions

| [`SchemaError`](_autosummary/looks.spec.html.md#looks.spec.SchemaError)         | A serialised document this build cannot read.                                                              |
|----------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------|
| [`SpanUnsupported`](_autosummary/looks.spec.html.md#looks.spec.SpanUnsupported)     | An `Effect.at` given to an implementation that cannot be gated.                                            |
| [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)           | A Look or a plan that cannot mean what it says.                                                            |
| [`UnresolvedParameter`](_autosummary/looks.spec.html.md#looks.spec.UnresolvedParameter) | A [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) the probe did not answer, and which has no default. |

### *class* looks.spec.ClipSpec(`*`, width, height, fps, duration_s=None, pix_fmt=None, color_range=None, color_space=None, sar=None, origin_s=None, color_assumed=False)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The clip a plan is compiled **against**. Not a file, not bytes.

The colour fields are not decoration; without them the plan’s central
promise is false. Measured on an untagged full-range source against a
correctly-tagged reference, the max channel error is 27/255 fixing
**neither** range nor matrix, **19** fixing range only, **20** fixing matrix
only, and **2** fixing both. Two independent unknowns, and half a fix is
barely a fix — so two clips identical in geometry but differing in colour
produce visibly different pixels through the same LUT, and a
[`plan_hash()`](_autosummary/looks.spec.html.md#looks.spec.plan_hash) that omits them is lying.

`sar` is here because `xfade` silently tolerates a sample-aspect
mismatch and stamps its output 1:1 — the false-permission direction, in a
package built on refusal.

`None` means **not declared**, which is a third value and never a synonym
for a default.

### Examples

```pycon
>>> c = ClipSpec(width=1920, height=1080, fps=30.0)
>>> c.color_range is None            # untagged is a THIRD value
True
>>> c.aspect
1.7777777777777777
>>> ClipSpec(width=0, height=1080, fps=30.0)
Traceback (most recent call last):
...
looks.spec.SpecError: a ClipSpec needs positive dimensions, got 0x1080
```

#### *property* aspect *: [float](https://docs.python.org/3/builtins/functions.html#float)*

Display aspect, honouring `sar` when it is declared.

#### color_assumed *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

`color_space` was **assumed** by the caller (rule 22’s escape), not
read from the file. It is part of the plan’s identity: a plan built on a
guess must not hash like one built on a probe.

#### *property* colour_is_declared *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether both colour unknowns are answered.

Read this before trusting a colour operation: half the tags is barely
better than none.

### Examples

```pycon
>>> ClipSpec(width=2, height=2, fps=1.0).colour_is_declared
False
>>> ClipSpec(width=2, height=2, fps=1.0, color_range="limited",
...          color_space="bt709").colour_is_declared
True
```

#### origin_s *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[float](https://docs.python.org/3/builtins/functions.html#float)]*

The filter-timeline time of this part’s frame 0, as the host’s decoder
will see it. **\`None\` means undeclared, and undeclared is not 0.**

Measured (rule 28): an INPUT-side `-ss` rebases the filter timeline to
0, an OUTPUT-side one does not. So what a [`Span`](_autosummary/looks.spec.html.md#looks.spec.Span) of “4 s to 5 s”
selects is a property of *the host’s seek style*, not of the clip — and
assuming 0 for a host that seeks on the output side puts the right look
on the wrong frames, with no error anywhere. `muvid` seeks input-side, so
0 is correct for the first consumer and wrong in general, which is
exactly why it must be said rather than defaulted.

### looks.spec.EMPTY *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Any](https://docs.python.org/3/library/typing.html#typing.Any)]* *= {}*

An empty, immutable mapping — the default for every mapping field here.

A shared frozen singleton rather than `field(default_factory=dict)`:
`frozen=True` prevents *rebinding* a field, not mutating the dict behind
it, so a mutable default lets [`look_hash()`](_autosummary/looks.spec.html.md#looks.spec.look_hash) change after a Look has been
built, hashed and stored — and makes the objects unhashable despite the
decorator generating `__hash__`.

### *class* looks.spec.Effect(`*`, name, params=FrozenMap(), at=None, impl=None, backend=None, metadata=FrozenMap())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One named operation the caller asks for. Pure data; no tier, no impl.

`name` is the **capability** (`"flatten"`, `"posterize"`), never an
implementation. `impl` and `backend` pin *which* answer serves
it — and neither bypasses the ceiling: a pinned implementation above the
policy is still refused, because a pin says which one you want, not that you
may have it.

`metadata` is identity-free labelling and never enters
[`look_hash()`](_autosummary/looks.spec.html.md#looks.spec.look_hash).

### Examples

```pycon
>>> e = Effect(name="posterize", params={"levels": 18})
>>> e.name, e.params["levels"]
('posterize', 18)
>>> e.is_resolved
True
>>> Effect(name="flatten", params={"scale": Ref("s")}).is_resolved
False
>>> Effect(name="")
Traceback (most recent call last):
...
looks.spec.SpecError: an Effect needs a capability name
```

#### *property* is_resolved *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether every parameter is concrete.

#### *property* refs *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Ref](_autosummary/looks.spec.html.md#looks.spec.Ref), ...]*

Every deferred parameter, in no particular order.

#### resolved(probe)

A copy with every [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) replaced, or raise.

* **Return type:**
  [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)

### *class* looks.spec.ImplRef(`*`, effect, impl, backend, terms, requires_filters=(), impl_version='1', timeline=True, time_varying=None, rgb_only=None, preference=0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What an implementation declares about itself — **terms, never a tier**.

A tier is a position on a policy ladder; terms are what was observed. An
implementation that could declare its own tier could declare itself
acceptable, which is the same failure as an `Effect` carrying one.

#### effect

The capability served.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### impl

`"<effect>.<backend>.<variant>"`, globally unique.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### backend

`"ffmpeg"` | `"frame"` | `"external"`.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### terms

What it is. See [`looks.licence.Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms).

* **Type:**
  [`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms)

#### requires_filters

ffmpeg filters this implementation emits.

* **Type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### impl_version

A behaviour lock, not a receipt — “same interface,
changed behaviour” bumps it, and it enters [`plan_hash()`](_autosummary/looks.spec.html.md#looks.spec.plan_hash)
**unconditionally**.

* **Type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### timeline

Whether it can be gated to an `Effect.at`. Answers a
different question from [`time_varying`](_autosummary/looks.spec.html.md#looks.spec.ImplRef.time_varying) and the two are close
to inverses in practice: `motion.ffmpeg.crop` compiles to
`zoompan`/`crop` expressions that read `in_time` and has
**no** timeline support (`timeline=False`), while every static
grade has timeline support (`timeline=True`) and never reads the
clock. See issue #17.

* **Type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

#### time_varying

Whether this implementation’s own fragment reads the
clock **regardless of any span** — true only for a camera move
whose expressions reference `in_time`. Distinct from
[`Step.time_varying`](_autosummary/looks.spec.html.md#looks.spec.Step.time_varying), which also accounts for an
`Effect.at` Span gating an otherwise-static filter with
`enable='between(t,...)'`.

\*\*Tri-state, and `None` is not `False`.\*\* The same rule as
`Step.cpu_seconds` and
[`can_flicker`](_autosummary/looks.frame_dependency.html.md#id0):
“we were not told” and “it does not” are different claims, and only
one of them is a guarantee a caller may act on. An implementation
registered without declaring this reads as **unknown**, never as
“does not read the clock” — a silent `False` here is exactly the
false permission that would let muvid#73’s ramp restart ship
unwarned. [`looks.ffmpeg.register_defaults()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.register_defaults) requires every
built-in implementation to declare it explicitly for this reason.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

#### rgb_only

Whether the implementation has a step that only takes RGB,
so the backend converts the picture to RGB and back around it
(rule 22: on such a step the clip’s colour space must be declared
or assumed, because the converter’s own guess shifts luma on
ffmpeg 6.1). Declared on the implementation so the backend-agnostic
compiler asks one flag instead of knowing any backend’s filter
list. **Tri-state:** `None` is undeclared. For an
`ffmpeg` implementation `EffectRegistry.register()` settles
it from `requires_filters` (and refuses `False` on an RGB-only
filter), so rule 22 never sees `None` there; a `frame`
implementation is always `True` (the pipe hands it RGB frames; it
may not declare `False`); for another backend `None` is not
asserted, and only `True` triggers rule 22.
Changing it changes the backend’s pixels: bump `impl_version`.

* **Type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

#### preference

Explicit tiebreak within one tier; lower wins.

* **Type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### Examples

```pycon
>>> from looks.licence import terms_for
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0],
...                requires_filters=("lut3d",))
>>> impl.impl_version
'1'
>>> impl.timeline
True
>>> impl.time_varying is None      # undeclared is unknown, not False
True
>>> impl.rgb_only is None
True
```

#### *property* tier *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[Tier](_autosummary/looks.licence.html.md#looks.licence.Tier)]*

The rung its terms project onto, or `None` when off the ladder.

Derived on read, never stored — so it cannot drift from the terms.

### looks.spec.LOOK_SCHEMA *= 'looks.look/v1'*

Schema tags. Two kinds, two independent lifecycles — which is exactly why a
future migration registry must be keyed on `(kind, from_version)` and never
on `(from, to)`. `an` paid for that with an#77: two kinds at the same
version number, and the wrong migration silently running against the wrong
document.

### *class* looks.spec.Look(\*, steps=(), name='', policy=Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)), target=Target.EXTERNAL, metadata=FrozenMap(), version=1)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

An ordered stack of Effects plus a policy. The artifact you ship.

`a + b` concatenates the steps and takes the **stricter** of the two
policies, never the looser — a guarantee composition can silently relax is
not a guarantee. Widening is always a separate deliberate act
([`with_policy()`](_autosummary/looks.spec.html.md#looks.spec.Look.with_policy)).

`policy` is **not** part of [`look_hash()`](_autosummary/looks.spec.html.md#looks.spec.look_hash): a ceiling changes what
a Look is *allowed* to compile to, never what it asks for.

### Examples

```pycon
>>> from looks.licence import Policy, Tier
>>> safe = Look(name="grade", steps=(Effect(name="gamma"),),
...             policy=Policy(max_tier=Tier.PERMISSIVE))
>>> lab = Look(steps=(Effect(name="flatten"),))
>>> (safe + lab).policy.max_tier          # the STRICTER survives
<Tier.PERMISSIVE: 'permissive'>
>>> len((safe + lab).steps)
2
>>> (safe + lab).with_policy(lab.policy).policy.max_tier
<Tier.COPYLEFT_TOOL: 'copyleft_tool'>
```

#### *property* is_resolved *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether the whole Look is concrete.

#### *property* refs *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Ref](_autosummary/looks.spec.html.md#looks.spec.Ref), ...]*

Every deferred parameter across every step.

#### with_policy(policy)

A copy under a different ceiling — the deliberate widening act.

* **Return type:**
  [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)

### *class* looks.spec.LookPlan(\*, steps=(), clip=None, env=None, look_name='', policy=Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)), probe=FrozenMap(), metadata=FrozenMap(), version=1)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The compiled pipeline: what will run, against which clip and which binary.

The **env fingerprint belongs here and not on the Look**. A `Look` is
portable data; a `LookPlan` is compiled against one binary whose filter
set and licence are part of what determines the pixels — so it says which
one, and that enters [`plan_hash()`](_autosummary/looks.spec.html.md#looks.spec.plan_hash). Folding the environment in does not
break portability, because the portable artifact is the Look.

**The plan holds no live callables.** A plan with a closure in it cannot be
serialised, diffed or hashed, which is the entire reason this shape was
adopted. The callable is resolved from the registry at execution time, by
the runner.

Deliberately not modelled: peak memory and streaming shape. Those are the
executor’s invariant, and a plan claiming to predict them is an invitation
to write the `looks.render()` this package is chartered to stay out of.

### Examples

```pycon
>>> plan = LookPlan()
>>> plan.total_cpu_seconds
0.0
>>> plan.has_unknown_costs
False
>>> plan.realtime_factor is None     # no clip to divide by
True
```

#### *property* has_unknown_costs *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether anything is unpriced. A gate reads this, not the sum.

#### *property* known_cpu_seconds *: [float](https://docs.python.org/3/builtins/functions.html#float)*

The priced part only — the honest half of the pair.

#### *property* realtime_factor *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[float](https://docs.python.org/3/builtins/functions.html#float)]*

CPU-seconds per second of output, or `None` when anything is unknown.

The asymmetry against [`total_cpu_seconds`](_autosummary/looks.spec.html.md#looks.spec.LookPlan.total_cpu_seconds) is deliberate: a sum
must be total to compose, but a headline ratio a human acts on must not
fabricate. Returning `0.0` for “we did not know” is reelee#208’s
failure mode, where a `$0.00`-because-unknown read as “under the
threshold, spend freely”.

#### *property* time_varying *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[bool](https://docs.python.org/3/builtins/functions.html#bool)]*

Whether any compiled step reads the clock — see [`Step.time_varying`](_autosummary/looks.spec.html.md#looks.spec.Step.time_varying).

The question issue #17 was filed for: a consumer that renders a blend
as a separate input-seeked invocation (input-side `-ss` rebases the
filter clock to 0) needs to know, per compiled fragment, whether that
rebasing can affect it. `not impl.timeline` answers a different
question and gets it wrong on three of the four filters that matter —
this property is the one to ask instead.

\*\*Tri-state, and a known `True` wins over an unknown step.\*\* One
step that certainly reads the clock makes the plan `True` even if
another step’s implementation never declared itself — a plan is not
“unknown” about the one thing it is sure of. Absent any certain
`True`, an unknown step poisons the answer to `None`: “every step
we could classify does not read the clock” is not “nothing here
reads the clock”, the same asymmetry [`has_unknown_costs`](_autosummary/looks.spec.html.md#looks.spec.LookPlan.has_unknown_costs) keeps
separate from [`total_cpu_seconds`](_autosummary/looks.spec.html.md#looks.spec.LookPlan.total_cpu_seconds).

#### *property* total_cpu_seconds *: [float](https://docs.python.org/3/builtins/functions.html#float)*

Sum with unknown coerced to `0.0` — a documented **lower bound**.

Total so sums compose. Read it beside [`unknown_step_count`](_autosummary/looks.spec.html.md#looks.spec.LookPlan.unknown_step_count), never
alone: the true cost is this *plus an unknown amount* spread over that
many steps.

#### *property* unknown_step_count *: [int](https://docs.python.org/3/builtins/functions.html#int)*

How many steps carry no cost at all.

### looks.spec.REF_MARKER *= '$ref'*

The reserved key that marks a deferred parameter in serialised form.

Documented cost: a parameter whose legitimate value is a mapping containing
this exact key is inexpressible. The decoder is strict about the shape, so
the ambiguity raises rather than being hit silently.

### *class* looks.spec.Ref(key, default=<object object>)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A parameter that cannot be known until the clip is measured.

Serialised as `{"$ref": "flatten_scale", "default": 0.5}`. Per-parameter
on purpose: a diff shows exactly which knobs are clip-dependent, and a Ref
with no default that the probe does not answer **raises**.

Rejected alternative — a per-clip `variants` table. It is JSON-native and
would work, but it cannot express the design’s central rule (\*this parameter
must be measured, and there is no global fallback\*), because a missing entry
is either a `KeyError` or a silent fall-through to the base.

### Examples

```pycon
>>> Ref("flatten_scale").has_default
False
>>> Ref("flatten_scale", 0.5).has_default
True
```

#### *property* has_default *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether absence from the probe is tolerable.

#### resolve(probe, `*`, where='')

The value for this Ref, or raise.

### Examples

```pycon
>>> Ref("s", 0.5).resolve({})
0.5
>>> Ref("s").resolve({}, where="flatten.scale")
Traceback (most recent call last):
...
looks.spec.UnresolvedParameter: flatten.scale needs 's'...
```

* **Return type:**
  [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)

### *exception* looks.spec.SchemaError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A serialised document this build cannot read.

### *class* looks.spec.Span(start=None, end=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Seconds, relative to frame 0 **as the host’s decoder will see it**.

Says *where a look applies*. It never says where a cut is — that is the
caller’s, and the distinction is what keeps this package out of the EDL.

### Examples

```pycon
>>> Span(1.0, 3.5).duration
2.5
>>> Span(None, None).is_whole
True
>>> Span(3.0, 1.0)
Traceback (most recent call last):
...
looks.spec.SpecError: a Span must not end before it starts: 3.0 -> 1.0
```

#### *property* duration *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[float](https://docs.python.org/3/builtins/functions.html#float)]*

Length in seconds, or `None` when either end is open.

#### *property* is_whole *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Whether this span covers everything (both ends open).

### *exception* looks.spec.SpanUnsupported

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

An `Effect.at` given to an implementation that cannot be gated.

### *exception* looks.spec.SpecError

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

A Look or a plan that cannot mean what it says.

### *class* looks.spec.Step(`*`, effect, impl, tier, params=FrozenMap(), at=None, payload=FrozenMap(), cpu_seconds=None, metadata=FrozenMap())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One compiled operation. A tier appears here, read and not asserted.

`payload` is backend-shaped and the asymmetry is deliberate: an
`ffmpeg` payload is fully inspectable (read a stored plan and see the
exact filtergraph), while `frame` and `external` payloads are only
*nameable*.

\*\*A payload names a registry key, never a `module:attr` import path.\*\* A
plan is a document, documents arrive from places, and a document that can
name `os:system` is a remote-code-execution primitive wearing a schema
tag.

`cpu_seconds` is `None` for unknown, **never zero**.

### Examples

```pycon
>>> from looks.licence import terms_for
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0])
>>> from looks.licence import Tier
>>> s = Step(effect="lut3d", impl=impl, tier=Tier.WEAK_COPYLEFT,
...          payload={"filter": "lut3d=look.cube"})
>>> s.payload["filter"]
'lut3d=look.cube'
>>> s.cpu_seconds is None            # unknown, not free
True
```

An impl that declares it does not read the clock stays that way — gate
it to a span and it does, regardless (issue #17, the question
`ImplRef.timeline` looks like but is not):

```pycon
>>> from dataclasses import replace
>>> static = replace(s, impl=replace(impl, time_varying=False))
>>> static.time_varying
False
>>> replace(static, at=Span(1.0, 2.0)).time_varying
True
```

An impl that never declared it reads as **unknown**, not `False`:

```pycon
>>> s.time_varying is None
True
```

#### *property* time_varying *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[bool](https://docs.python.org/3/builtins/functions.html#bool)]*

Whether this compiled fragment reads the clock (issue #17).

Not `not self.impl.timeline` — that field means “can be gated to a
span”, which is close to the *inverse* of this question: the one
genuinely clock-reading implementation registered today
(`motion.ffmpeg.crop`, whose `zoompan`/`crop` expressions
reference `in_time`) has **no** timeline support, while every static
grade has it and never reads the clock.

**Tri-state.** A span that actually bounds something is a *certain*
`True` regardless of what the implementation declares — it compiles
with `enable='between(t,...)'` no matter what — using the same
predicate [`looks.ffmpeg.gated()`](_autosummary/looks.ffmpeg.html.md#looks.ffmpeg.gated) uses to decide whether to emit
one ([`Span.is_whole`](_autosummary/looks.spec.html.md#looks.spec.Span.is_whole), so the two never drift apart). Absent
that, the answer is exactly [`ImplRef.time_varying`](_autosummary/looks.spec.html.md#looks.spec.ImplRef.time_varying), unknown
included: an implementation that never declared it does not become
“does not read the clock” just because no span was given either.

### *class* looks.spec.Target(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What a Look’s parameters resolve **against** — RULE N.

- `EXTERNAL` — a fixed target outside the material: a delivery
  contract, a reference palette, a colour conform. One clip’s probe answers
  it, and [`resolve()`](_autosummary/looks.spec.html.md#looks.spec.resolve) serves it.
- `SET_RELATIVE` — the target *is the set’s own distribution*. The
  answer for one clip depends on every other clip, so only
  [`resolve_across()`](_autosummary/looks.spec.html.md#looks.spec.resolve_across) can serve it and [`resolve()`](_autosummary/looks.spec.html.md#looks.spec.resolve) **raises**.

That refusal is the measured lesson as a type: normalising the OUTPUT across
sources is not a thing you can compute from one clip.

The field is `target` and **not** `intent="style"|"grade"`: a colour
conform is a *normalisation* whose target is external and fixed, and under a
style/grade wording it would have to be mislabelled.

### *exception* looks.spec.UnresolvedParameter

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) the probe did not answer, and which has no default.

Deliberately a refusal rather than a fallback. The measured lesson: one
global flattening scale made the softest of three sources softer still
(46 -> 38, against 35 -> 72 and 117 -> 114), so it became the softest thing
on screen. A silent global fallback is exactly that mistake, re-armed.

### looks.spec.look_from_dict(d)

Rebuild a Look. An unrecognised tag is refused; a missing one is v1.

### Examples

```pycon
>>> look = Look(name="x", steps=(Effect(name="lut3d", params={"a": Ref("r")}),))
>>> back = look_from_dict(look_to_dict(look))
>>> back.steps[0].params["a"]
Ref(key='r', default=<object object at ...>)
>>> look_from_dict({"schema": "looks.look/v9"})
Traceback (most recent call last):
...
looks.spec.SchemaError: this build reads 'looks.look/v1'...
```

* **Return type:**
  [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)

### looks.spec.look_hash(look)

Structural identity of the authored **intent**.

Registry-independent, environment-independent, **policy-independent**.
`metadata` is excluded (labelling, not identity) and so is `policy`: a
ceiling changes what a Look may compile to, never what it asks for.

### Examples

```pycon
>>> from looks.licence import Policy, Tier
>>> a = Look(name="x", steps=(Effect(name="gamma", params={"g": 1.1}),))
>>> look_hash(a) == look_hash(replace(a, name="y"))       # name IS identity
False
>>> look_hash(a) == look_hash(replace(a, metadata={"who": "thor"}))
True
>>> look_hash(a) == look_hash(a.with_policy(Policy(max_tier=Tier.PURE)))
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.spec.look_to_dict(look)

A JSON-able form of a Look, carrying its schema tag.

### Examples

```pycon
>>> d = look_to_dict(Look(name="x", steps=(Effect(name="lut3d"),)))
>>> d["schema"], d["name"]
('looks.look/v1', 'x')
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.spec.output_key(plan, source_digest)

The content-addressed key of what this plan makes from these bytes.

`source_digest` is a digest of the source’s **content**, never its path or
its URL. That signature is `falaw`’s D1 defect stated as a type: keying on
upstream *URLs* made a byte-identical regeneration miss the cache.

`looks` computes the formula and **refuses to open the file**, because
reading bytes is execution.

### Examples

```pycon
>>> k = output_key(LookPlan(), "a" * 64)
>>> len(k)
64
>>> k == output_key(LookPlan(), "b" * 64)
False
>>> output_key(LookPlan(), "/path/to/clip.mp4")
Traceback (most recent call last):
...
looks.spec.SpecError: source_digest must be a content digest...
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.spec.plan_from_dict(d, `*`, impls)

Rebuild a plan, given the implementations its steps name.

**\`\`impls\`\` is required, and a step naming one that is absent raises.** A
serialised step carries its implementation’s *key*, not its
[`Terms`](_autosummary/looks.licence.html.md#looks.licence.Terms) — and reconstructing an `ImplRef` from a key
alone would mean inventing the terms, which is inventing a licence verdict.
In a package whose thesis is that unknown refuses, a plan that rehydrates
into a confident tier nobody observed is the worst possible artifact.

So the caller supplies the registry it trusts, and a plan built against
implementations this process does not have is a refusal rather than a guess.
That is also what makes a stored plan safe to receive from elsewhere: it
cannot name its way into a capability the receiving process did not already
install.

* **Raises:**
  [**SchemaError**](_autosummary/looks.spec.html.md#looks.spec.SchemaError) – An unrecognised schema tag, or a step naming an
      implementation `impls` does not carry.
* **Return type:**
  [`LookPlan`](_autosummary/looks.spec.html.md#looks.spec.LookPlan)

### Examples

```pycon
>>> from looks.licence import terms_for, Tier
>>> impl = ImplRef(effect="lut3d", impl="lut3d.ffmpeg.default",
...                backend="ffmpeg", terms=terms_for("ffmpeg")[0])
>>> plan = LookPlan(steps=(Step(effect="lut3d", impl=impl,
...                             tier=Tier.WEAK_COPYLEFT,
...                             payload={"filter": "lut3d=x.cube"}),))
>>> back = plan_from_dict(plan_to_dict(plan), impls={impl.impl: impl})
>>> plan_hash(back) == plan_hash(plan)
True
```

A plan naming an implementation this process lacks is refused, not
approximated:

```pycon
>>> plan_from_dict(plan_to_dict(plan), impls={})
Traceback (most recent call last):
...
looks.spec.SchemaError: this plan names implementations this process
does not have: ['lut3d.ffmpeg.default']...
```

### looks.spec.plan_hash(plan)

Identity of the compiled pipeline — *will this produce the same pixels?*

Folds, per step: the implementation key **and its version**, the resolved
parameters, the span and the compiled payload; plus the clip’s geometry
**and its colour state**, and the environment fingerprint.

`impl_version` folds in **unconditionally**. `nw` and `falaw` omit
theirs when it equals its default; that is a *migration device* protecting
an installed base of cache keys, and `looks` has no installed base. Do not
copy the sentinel.

### Examples

```pycon
>>> plan_hash(LookPlan()) == plan_hash(LookPlan())
True
>>> a = LookPlan(clip=ClipSpec(width=2, height=2, fps=1.0))
>>> b = LookPlan(clip=ClipSpec(width=2, height=2, fps=1.0,
...                            color_range="full"))
>>> plan_hash(a) == plan_hash(b)      # colour state is identity
False
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.spec.plan_to_dict(plan)

A JSON-able form of a plan, carrying its schema tag.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.spec.resolve(look, probe={})

Replace every [`Ref`](_autosummary/looks.spec.html.md#looks.spec.Ref) from one clip’s `probe`.

The **identity** on a Look holding no Refs, so a caller who already has
numbers never meets this function.

* **Raises:**
  * [**SpecError**](_autosummary/looks.spec.html.md#looks.spec.SpecError) – The Look is `SET_RELATIVE` — RULE N. Its target is the
        set’s own distribution, which one clip cannot supply.
  * [**UnresolvedParameter**](_autosummary/looks.spec.html.md#looks.spec.UnresolvedParameter) – A Ref with no default that `probe` does not
        answer.
* **Return type:**
  [`Look`](_autosummary/looks.spec.html.md#looks.spec.Look)

### Examples

```pycon
>>> look = Look(steps=(Effect(name="flatten", params={"scale": Ref("s")}),))
>>> resolve(look, {"s": 0.75})[0].params["scale"]
0.75
>>> resolve(Look(steps=(Effect(name="lut3d"),)))     # identity
Look(steps=(Effect(name='lut3d', ...),), ...)
```

A set-relative Look refuses the single-clip resolver:

```pycon
>>> resolve(Look(target=Target.SET_RELATIVE), {})
Traceback (most recent call last):
...
looks.spec.SpecError: this Look is SET_RELATIVE...
```

### looks.spec.resolve_across(look, probes)

One resolved Look per probe — N in, N out.

The resolver for a target that is the set’s own distribution. This function
does **not** compute the cross-clip answer: it applies per-clip probes a
caller has already solved for, because choosing them requires running the
effect, and running things is not this package’s job. See
[`looks.measure`](_autosummary/looks.html.md#looks.measure) for the measurement half.

### Examples

```pycon
>>> look = Look(target=Target.SET_RELATIVE,
...             steps=(Effect(name="flatten", params={"scale": Ref("s")}),))
>>> got = resolve_across(look, [{"s": 0.5}, {"s": 0.5}, {"s": 0.75}])
>>> [lk[0].params["scale"] for lk in got]
[0.5, 0.5, 0.75]
```

Each result is EXTERNAL: the set-relative question has been answered,
and re-resolving would ask it again against a different set.

```pycon
>>> got[0].target
<Target.EXTERNAL: 'external'>
>>> resolve_across(look, [])
Traceback (most recent call last):
...
looks.spec.SpecError: resolve_across needs at least one probe...
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Look`](_autosummary/looks.spec.html.md#looks.spec.Look), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### looks.spec.select_impl(effect, candidates, \*, policy=Policy(max_tier=<Tier.COPYLEFT_TOOL: 'copyleft_tool'>, allow_field_restricted=frozenset(), order=(<Tier.PURE: 'pure'>, <Tier.PERMISSIVE: 'permissive'>, <Tier.WEAK_COPYLEFT: 'weak_copyleft'>, <Tier.COPYLEFT_TOOL: 'copyleft_tool'>, <Tier.COPYLEFT_SHIPPED: 'copyleft_shipped'>)), available_filters=None)

Choose an implementation for `effect`, or raise saying why not.

In order: honour an explicit `impl` or `backend` pin, drop anything the
environment cannot run, drop anything the policy refuses, drop anything that
cannot be gated when the effect has a span, then take the lowest tier and
break ties on [`ImplRef.preference`](_autosummary/looks.spec.html.md#looks.spec.ImplRef.preference).

**A pin narrows, it never permits.** A pinned implementation the policy
refuses is still refused — otherwise the pin is a way to assert a tier,
which is the thing [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect) deliberately cannot do.

* **Raises:**
  * [**SpecError**](_autosummary/looks.spec.html.md#looks.spec.SpecError) – Nothing survived, with the reason.
  * [**SpanUnsupported**](_autosummary/looks.spec.html.md#looks.spec.SpanUnsupported) – Every survivor refuses a span the effect carries.
* **Return type:**
  [`ImplRef`](_autosummary/looks.spec.html.md#looks.spec.ImplRef)

### Examples

```pycon
>>> from looks.licence import terms_for, Policy, Tier
>>> ff = terms_for("ffmpeg")[0]
>>> cands = [ImplRef(effect="blur", impl="blur.ffmpeg.gblur",
...                  backend="ffmpeg", terms=ff, requires_filters=("gblur",))]
>>> select_impl(Effect(name="blur"), cands).impl
'blur.ffmpeg.gblur'
```

A filter this build lacks removes the candidate:

```pycon
>>> select_impl(Effect(name="blur"), cands,
...             available_filters=frozenset({"scale"}))
Traceback (most recent call last):
...
looks.spec.SpecError: no implementation of 'blur' survived...
```


# _autosummary/looks.stages.html.md

# looks.stages

The canonical stage order, and a check that warns when a Look departs from it.

The effect catalogue (`docs/research/13` §1.3) states an order that is
load-bearing rather than aesthetic:

```default
geometry -> grade -> flatten -> look (LUT, posterize) -> optical -> grain
```

Five measured constraints sit behind it: nothing that resamples after
`posterize` (downscale-after-posterize left 359 distinct colours where
downscale-before left 77); `flatten` before the LUT; `grain` last (before a
LUT it is colour-mapped, before `posterize` it is quantised away); optical
effects after the look; `deband` before `posterize`.

`looks` **validates and warns, never reorders**: the order asked for is the
order compiled, and a departure from the canon is sometimes deliberate. The
stage is a property of *what an effect does*, so it is declared here per
effect, never per implementation (the same rule that puts parameter checks in
`looks.compile` rather than inside a compiler). An effect with no stage is
unconstrained, and the table is an argument of [`check_stage_order()`](_autosummary/looks.stages.html.md#looks.stages.check_stage_order).

Callers who want a refusal rather than a warning escalate the category:
`warnings.simplefilter("error", StageOrderWarning)`.

### Examples

```pycon
>>> from looks.spec import Effect
>>> check_stage_order([Effect(name="grain"), Effect(name="lut3d")])
['lut3d (stage look) follows grain (stage grain); the canonical order is geometry -> grade -> flatten -> look -> optical -> grain']
>>> check_stage_order([Effect(name="lut3d"), Effect(name="grain")])
[]
```

### Module Attributes

| [`EFFECT_STAGES`](_autosummary/looks.stages.html.md#looks.stages.EFFECT_STAGES)      | Effect name -> stage.                                                                           |
|---------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| [`RESAMPLING_EFFECTS`](_autosummary/looks.stages.html.md#looks.stages.RESAMPLING_EFFECTS) | Effects that resample, interpolate or smooth the picture, and so manufacture in-between values. |
| [`QUANTISER`](_autosummary/looks.stages.html.md#looks.stages.QUANTISER)          | The effect after which nothing may resample.                                                    |

### Functions

| [`check_stage_order`](_autosummary/looks.stages.html.md#looks.stages.check_stage_order)(effects, \*[, stages, ...])   | Describe each departure from the canonical order; empty when there is none.   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|

### Classes

| [`Stage`](_autosummary/looks.stages.html.md#looks.stages.Stage)(\*values)   | Pipeline stages, in canonical order.   |
|--------------------------------------------------------------------|----------------------------------------|

### Exceptions

| [`StageOrderWarning`](_autosummary/looks.stages.html.md#looks.stages.StageOrderWarning)   | A Look puts an effect in a stage the catalogue measured as wrong.   |
|----------------------------------------------------------------------|---------------------------------------------------------------------|

### looks.stages.EFFECT_STAGES *: [Mapping](https://docs.python.org/3/library/typing.html#typing.Mapping)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Stage](_autosummary/looks.stages.html.md#looks.stages.Stage)]* *= {'colorbalance': Stage.GRADE, 'contrast': Stage.GRADE, 'curves': Stage.GRADE, 'fill': Stage.GEOMETRY, 'fit': Stage.GEOMETRY, 'flatten': Stage.FLATTEN, 'gamma': Stage.GRADE, 'gradient_map': Stage.LOOK, 'grain': Stage.GRAIN, 'halation': Stage.OPTICAL, 'levels': Stage.GRADE, 'lut3d': Stage.LOOK, 'motion': Stage.GEOMETRY, 'posterize': Stage.LOOK, 'saturation': Stage.GRADE, 'stretch': Stage.GEOMETRY, 'vignette': Stage.OPTICAL}*

Effect name -> stage. An effect absent from here is unconstrained.

### looks.stages.QUANTISER *= 'posterize'*

The effect after which nothing may resample.

### looks.stages.RESAMPLING_EFFECTS *= frozenset({'blur', 'fill', 'fit', 'gate_weave', 'gradient_map', 'lut3d', 'motion', 'region', 'ripple', 'sharpen', 'stretch'})*

Effects that resample, interpolate or smooth the picture, and so manufacture
in-between values. After `posterize` they un-quantise it. Includes the LUT
effects (posterise-then-LUT: 96 distinct colours against LUT-then-posterise’s
51, note 05) and `gate_weave`, which has no stage but still resamples.

### *class* looks.stages.Stage(\*values)

Bases: [`IntEnum`](https://docs.python.org/3/library/enum.html#enum.IntEnum)

Pipeline stages, in canonical order.

### *exception* looks.stages.StageOrderWarning

Bases: [`UserWarning`](https://docs.python.org/3/builtins/exceptions.html#UserWarning)

A Look puts an effect in a stage the catalogue measured as wrong.

### looks.stages.check_stage_order(effects, `*`, stages={'colorbalance': Stage.GRADE, 'contrast': Stage.GRADE, 'curves': Stage.GRADE, 'fill': Stage.GEOMETRY, 'fit': Stage.GEOMETRY, 'flatten': Stage.FLATTEN, 'gamma': Stage.GRADE, 'gradient_map': Stage.LOOK, 'grain': Stage.GRAIN, 'halation': Stage.OPTICAL, 'levels': Stage.GRADE, 'lut3d': Stage.LOOK, 'motion': Stage.GEOMETRY, 'posterize': Stage.LOOK, 'saturation': Stage.GRADE, 'stretch': Stage.GEOMETRY, 'vignette': Stage.OPTICAL}, resampling=frozenset({'blur', 'fill', 'fit', 'gate_weave', 'gradient_map', 'lut3d', 'motion', 'region', 'ripple', 'sharpen', 'stretch'}), quantiser='posterize')

Describe each departure from the canonical order; empty when there is none.

Each message names the offending (later) effect once, against the first
earlier effect that belongs after it.

### Examples

```pycon
>>> from looks.spec import Effect
>>> check_stage_order([Effect(name="posterize"), Effect(name="fit")])
['fit resamples the picture after posterize...']
>>> check_stage_order([Effect(name="fit"), Effect(name="saturation"), Effect(name="grain")])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]


# _autosummary/looks.transition.html.md

# looks.transition

How one shot gives way to the next — the vocabulary, not the graph.

ffmpeg’s `xfade` offers 58 transitions on this build. This package carries
**sixteen**, and the reason is the posture rather than the number: a name a
caller passes should be refused here, at the boundary, rather than discovered
three stages later as an ffmpeg error. Measured — an unrecognised curve produces

> [Parsed_xfade_0] const_values array too small for transition
> Error applying option ‘transition’ to filter ‘xfade’:

> > Not yet implemented in FFmpeg, patches welcome

which names neither the caller’s mistake nor the filter’s actual complaint. A
vocabulary we own is a vocabulary we can keep working across ffmpeg builds, and
translating at the boundary is the same rule `muvid`’s EDL and `an`’s camera
table already follow.

### Why this module emits no filter

Every other compiler here returns a string. This one returns **options**, because
`xfade` takes *two* video inputs and a compiled fragment in this package
references no input index at all — that is rule 20, and it is what lets a
fragment splice into a bare `-vf`, into a per-cut chain, and into a pipe’s
encoder half alike. A two-input filter cannot satisfy it.

So `looks` owns the curve names, the record, and the floor; the host owns the
filtergraph that wires two streams into an `xfade`. That is the same split as
everywhere else: this package decides *what*, the caller decides *where*.

### A short transition is a hard cut wearing a label, and the floor is not a constant

Measured counting frames that are neither source colour. The numbers below
were taken on ffmpeg 8.1 and re-verified unchanged on **6.1.6 and 9.0.1**,
which is why they are stated as a property of the filter rather than of a
build — `speed=0` and a height-1 frame both looked like properties of ffmpeg
until CI ran a different one:

|   fps | duration   | blended frames   |
|-------|------------|------------------|
|    30 | 0.30 s     | 8                |
|    30 | 0.10 s     | 2                |
|    30 | 0.04 s     | 1                |
|    30 | 0.033 s    | **0**            |
|    10 | 0.30 s     | 2                |
|    10 | 0.10 s     | **0**            |

So a transition shorter than about one frame period produces \*\*no blended frame
at all\*\* — the picture cuts, and the record says it faded. `duration=0` is
accepted by ffmpeg without complaint.

[`MIN_TRANSITION_S`](_autosummary/looks.transition.html.md#looks.transition.MIN_TRANSITION_S) is inherited from `muvid` at 0.04 s, which is exactly
one frame at 25 fps — which is where the number came from, and why it is \*too
small\* at lower rates. [`blended_frames()`](_autosummary/looks.transition.html.md#looks.transition.blended_frames) is the honest form: it takes the
rate, because the question does.

### Module Attributes

| [`TRANSITION_CURVES`](_autosummary/looks.transition.html.md#looks.transition.TRANSITION_CURVES)   | a curated subset of ffmpeg's 58, chosen because they read as deliberate edits rather than as effects.   |
|----------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|
| [`DFLT_CURVE`](_autosummary/looks.transition.html.md#looks.transition.DFLT_CURVE)          | The default curve.                                                                                      |
| [`MIN_TRANSITION_S`](_autosummary/looks.transition.html.md#looks.transition.MIN_TRANSITION_S)    | The floor below which a transition is a hard cut wearing a label.                                       |
| [`XFADE_KIND`](_autosummary/looks.transition.html.md#looks.transition.XFADE_KIND)          | ```<br/>`<br/>```<br/><br/>Transition.                                                                  |
| [`RIPPLE_KIND`](_autosummary/looks.transition.html.md#looks.transition.RIPPLE_KIND)         | The `kind` a [`Ripple`](_autosummary/looks.transition.html.md#looks.transition.Ripple) document carries, and must.        |

### Functions

| [`blended_frames`](_autosummary/looks.transition.html.md#looks.transition.blended_frames)(transition, fps, \*[, offset])     | How many frames will be a mixture of the two shots.              |
|----------------------------------------------------------------------------------------------------|------------------------------------------------------------------|
| [`check_visible`](_autosummary/looks.transition.html.md#looks.transition.check_visible)(transition, fps, \*[, offset])      | Raise unless the transition will actually be seen.               |
| [`is_hard_cut`](_autosummary/looks.transition.html.md#looks.transition.is_hard_cut)(transition, fps, \*[, offset])        | Will this transition produce no blended frame at all?            |
| [`max_blended_frames`](_autosummary/looks.transition.html.md#looks.transition.max_blended_frames)(transition, fps)               | The most frames this transition can blend, over every offset.    |
| [`xfade_options`](_autosummary/looks.transition.html.md#looks.transition.xfade_options)(transition, \*, offset[, fps, ...]) | The `xfade` options for this transition — options, not a filter. |

### Classes

| [`Ripple`](_autosummary/looks.transition.html.md#looks.transition.Ripple)(duration_s[, amplitude, wavelengths, ...])   | A dream transition: the picture ripples, blooms and dissolves into the next.   |
|------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|
| [`Transition`](_autosummary/looks.transition.html.md#looks.transition.Transition)(duration_s[, curve])                     | How a shot blends in from its predecessor.                                     |

### Exceptions

| [`TransitionError`](_autosummary/looks.transition.html.md#looks.transition.TransitionError)   | A transition that cannot be honoured as asked.   |
|--------------------------------------------------------------------|--------------------------------------------------|

### looks.transition.DFLT_CURVE *= 'fade'*

The default curve. A plain cross-fade, because it is the one that reads as
no decision at all.

### looks.transition.MIN_TRANSITION_S *= 0.04*

The floor below which a transition is a hard cut wearing a label. Inherited
from `muvid`, where it is 0.04 s — **exactly one frame at 25 fps**, which is
where the number comes from. It is therefore too small at lower rates, and
[`blended_frames()`](_autosummary/looks.transition.html.md#looks.transition.blended_frames) is the form that knows it: prefer that when the rate
is available, and treat this as the rate-free fallback it is.

### looks.transition.RIPPLE_KIND *= 'ripple'*

The `kind` a [`Ripple`](_autosummary/looks.transition.html.md#looks.transition.Ripple) document carries, and must.

### *class* looks.transition.Ripple(duration_s, amplitude=0.017578125, wavelengths=(0.14930555555555555, 0.057291666666666664), bloom=0.55)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A dream transition: the picture ripples, blooms and dissolves into the next.

Not a [`TRANSITION_CURVES`](_autosummary/looks.transition.html.md#looks.transition.TRANSITION_CURVES) name, because `xfade` cannot move a
pixel. It is two things the host already knows how to place, over one
window:

* [`dissolve`](_autosummary/looks.transition.html.md#looks.transition.Ripple.dissolve), an ordinary [`Transition`](_autosummary/looks.transition.html.md#looks.transition.Transition) for the host’s
  `xfade`, as for any other transition. It is `xfade`’s linear
  `fade`; the production this came from (issue #49) used a smoothstep
  blend, which no [`TRANSITION_CURVES`](_autosummary/looks.transition.html.md#looks.transition.TRANSITION_CURVES) name gives.
* [`effect()`](_autosummary/looks.transition.html.md#looks.transition.Ripple.effect), a single-input `ripple` effect, swelling from nothing
  at the window’s start to its peak at the middle of the fade and settling
  by its end. It compiles through [`looks.compile_look()`](_autosummary/looks.html.md#looks.compile_look) like any
  effect, so it carries a licence tier.

**Where the effect goes.** On the stream that holds *both* shots across the
window, the composite the dissolve produces, with `offset` the dissolve’s
start in *that stream’s own timeline*, after any `setpts` the host
applies. Two traps, both silent. A stream holding only the *incoming*
shot is the wrong one: `reeleehq/mixing`’s `_entrance` cross-fades a
cutaway from a transparent copy of itself, so its `xfade` output holds
the cutaway alone, and a ripple there would never move the outgoing scene.
In `mixing` the stream with both shots exists only after the overlay (a
post-overlay chain, the seam of reeleehq/mixing#115), with `offset=t0`.
And a host that cross-fades at offset 0 and then shifts the result with
`setpts` must pass the shifted start; the unshifted 0 runs the ripple on
the wrong frames.

**What it cannot do.** A window of about one frame period or less blends
nothing and ripples on at most one frame: call
[`check_visible()`](_autosummary/looks.transition.html.md#looks.transition.check_visible) on [`dissolve`](_autosummary/looks.transition.html.md#looks.transition.Ripple.dissolve) with the rate. The bloom’s blur
is sized from [`ClipSpec.height`](_autosummary/looks.spec.html.md#looks.spec.ClipSpec) at compile
time, while the warp scales with the frame at run time, so compile against
the clip the effect will actually run on. The motion’s phases are counted
from the window’s start, so the same record is the same picture wherever
the window lands.

Sizes are fractions of the frame (`amplitude` of its width,
`wavelengths` of its height), so a look reads the same at any resolution;
the defaults are 18 px and 86/33 px at 1024x576, judged on real footage.

### Examples

```pycon
>>> r = Ripple(1.0)
>>> r.dissolve
Transition(duration_s=1.0, curve='fade')
>>> e = r.effect(offset=6.3)
>>> e.name, e.params["start_s"], e.params["duration_s"]
('ripple', 6.3, 1.0)
>>> r.to_dict()["kind"]
'ripple'
>>> Ripple.from_dict(r.to_dict()) == r
True
>>> Ripple(1.0, bloom=2)
Traceback (most recent call last):
...
looks.transition.TransitionError: ripple: bloom must be a number in [0, 1]; got 2
```

A stored cross-fade is not read as a ripple, nor a ripple as a fade:

```pycon
>>> Ripple.from_dict({"duration_s": 1.0, "curve": "fade"})
Traceback (most recent call last):
...
looks.transition.TransitionError: not a Ripple document...
>>> Transition.from_dict(r.to_dict())
Traceback (most recent call last):
...
looks.transition.TransitionError: not a Transition document...
```

#### *property* dissolve *: [Transition](_autosummary/looks.transition.html.md#looks.transition.Transition)*

The cross-fade the host runs between the two shots.

#### effect(`*`, offset)

The warp, for the stream that holds both shots across the window.

`offset` is the dissolve’s start in *that* stream’s own timeline: the
number passed to `xfade` ([`xfade_options()`](_autosummary/looks.transition.html.md#looks.transition.xfade_options)) when the effect runs
on `xfade`’s output directly, or the shifted start when the host
moves that output with `setpts` first (see the class docstring). The
warp’s peak then lands on the fade’s midpoint.

* **Return type:**
  [`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)

#### *classmethod* from_dict(d)

A stored Ripple. An unknown key is refused, not ignored: a misspelt
`amplitde`, or a field from a newer version, would otherwise render
a different picture from the one stored.

* **Return type:**
  [`Ripple`](_autosummary/looks.transition.html.md#looks.transition.Ripple)

#### to_dict()

The transition as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### looks.transition.TRANSITION_CURVES *= frozenset({'circleclose', 'circleopen', 'dissolve', 'fade', 'fadeblack', 'fadewhite', 'slidedown', 'slideleft', 'slideright', 'slideup', 'smoothleft', 'smoothright', 'wipedown', 'wipeleft', 'wiperight', 'wipeup'})*

a curated subset of ffmpeg’s 58, chosen
because they read as deliberate edits rather than as effects. Adding one is a
decision — the point of an owned vocabulary is that it does not grow by
accident — and every name here is verified present in ffmpeg’s `xfade`.

* **Type:**
  The transitions this package offers

### *class* looks.transition.Transition(duration_s, curve='fade')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

How a shot blends in from its predecessor.

A record rather than a bare float, so the curve — and anything after it — is
an additive field rather than another shape change on something already
serialised.

The transition belongs to the shot it is *on*: it annotates that shot’s
**entrance**. `muvid`’s EDL keeps it that way so spans stay one per span, and
the reasoning for that invariant stays there — this is the vocabulary, not
the edit model.

### Examples

```pycon
>>> Transition(0.5)
Transition(duration_s=0.5, curve='fade')
>>> Transition(0.5, 'circleopen').curve
'circleopen'
```

A name outside the vocabulary is refused here, not by ffmpeg later:

```pycon
>>> Transition(0.5, 'starwipe')
Traceback (most recent call last):
...
looks.transition.TransitionError: 'starwipe' is not a transition this
package offers...
```

And a duration that cannot be a transition:

```pycon
>>> Transition(0.0)
Traceback (most recent call last):
...
looks.transition.TransitionError: a transition needs a positive
duration; got 0.0...
```

#### *property* dissolve *: [Transition](_autosummary/looks.transition.html.md#looks.transition.Transition)*

itself. Shared with [`Ripple`](_autosummary/looks.transition.html.md#looks.transition.Ripple), so a
host reads `t.dissolve` whatever kind of transition it was handed.

```pycon
>>> t = Transition(0.5)
>>> t.dissolve is t
True
```

* **Type:**
  The cross-fade the host runs

#### effect(`*`, offset)

The warp to add to the composite: `None`, a plain cross-fade has none.

Shared with [`Ripple.effect()`](_autosummary/looks.transition.html.md#looks.transition.Ripple.effect), so a host asks `t.effect(offset=t0)`
without an `isinstance` check.

```pycon
>>> Transition(0.5).effect(offset=1.0) is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Effect`](_autosummary/looks.spec.html.md#looks.spec.Effect)]

#### *classmethod* from_dict(d)

Rebuild a transition from [`to_dict()`](_autosummary/looks.transition.html.md#looks.transition.Transition.to_dict) output; `TransitionError` for another kind.

* **Return type:**
  [`Transition`](_autosummary/looks.transition.html.md#looks.transition.Transition)

#### to_dict()

The transition as a JSON-serialisable dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *exception* looks.transition.TransitionError

Bases: [`SpecError`](_autosummary/looks.spec.html.md#looks.spec.SpecError)

A transition that cannot be honoured as asked.

### looks.transition.XFADE_KIND *= 'xfade'*

`Transition.
to_dict` writes none, so a document without one is an `xfade` transition;
any other kind is refused rather than read as a fade.

* **Type:**
  The `kind` a [`Transition`](_autosummary/looks.transition.html.md#looks.transition.Transition) document may carry.
* **Type:**
  meth

### looks.transition.blended_frames(transition, fps, `*`, offset=None)

How many frames will be a mixture of the two shots.

\*\*This is a GUARANTEED MINIMUM unless you pass `offset``**, and that is not
a hedge — the count genuinely depends on where the transition starts. A
frame blends when its time ``k/fps` falls strictly inside
`(offset, offset + duration)`; an open interval of length `D` contains at
least `ceil(D) - 1` integers and at most `floor(D)`, and which one you
get is decided by the offset’s fractional position. Measured against ffmpeg:
0.10 s at 30 fps blends **2** frames at `offset=0.5` and **3** at
`offset=0.42`.

An earlier version returned `floor(D) - 1` and described it as the count.
That is below the true minimum whenever `D` is not an integer, so it
under-reported — the safe direction for [`is_hard_cut()`](_autosummary/looks.transition.html.md#looks.transition.is_hard_cut), but it
contradicted this module’s own measured table (0.04 s at 30 fps blends 1
frame; the formula said 0) and the tests never noticed because every row in
the parametrisation sat where the two formulas happen to agree.

```pycon
>>> blended_frames(Transition(0.30), 30)          # at least
8
>>> blended_frames(Transition(0.30), 30, offset=0.5)   # exactly
8
>>> blended_frames(Transition(0.10), 10)
0
>>> blended_frames(Transition(0.10), 30, offset=0.5)
2
>>> blended_frames(Transition(0.10), 30, offset=0.42)
3
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### looks.transition.check_visible(transition, fps, `*`, offset=None)

Raise unless the transition will actually be seen.

Call it when the rate is known. A transition that blends nothing is not a
subtle transition — it is a cut, and a record saying otherwise is the kind
of quiet disagreement between plan and picture this package exists to
prevent.

```pycon
>>> check_visible(Transition(0.30), 30)
>>> check_visible(Transition(0.05), 10)
Traceback (most recent call last):
...
looks.transition.TransitionError: a 0.05 s transition at 10 fps blends 0
frames...
```

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### looks.transition.is_hard_cut(transition, fps, `*`, offset=None)

Will this transition produce no blended frame at all?

Without `offset` this is “might it blend nothing, at some offset” — the
conservative reading, since [`blended_frames()`](_autosummary/looks.transition.html.md#looks.transition.blended_frames) returns the minimum.
With one it is the exact answer for that placement.

```pycon
>>> is_hard_cut(Transition(0.30), 30)
False
>>> is_hard_cut(Transition(0.10), 10)
True
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.transition.max_blended_frames(transition, fps)

The most frames this transition can blend, over every offset.

The companion to [`blended_frames()`](_autosummary/looks.transition.html.md#looks.transition.blended_frames)’ minimum. The pair is what makes the
uncertainty legible instead of hiding it inside a single number that is
right for one offset.

An open interval of length `D` contains at most `ceil(D)` integers —
NOT `floor(D)`, which is what intuition offers and what the first draft of
this function returned. A 0.04 s transition at 10 fps spans 0.4 of a frame
period and still blends one frame when it straddles a frame time
(`offset=0.17` puts the window at (1.7, 2.1), which contains 2). The
bracket test caught it.

```pycon
>>> blended_frames(Transition(0.25), 30), max_blended_frames(Transition(0.25), 30)
(7, 8)
>>> blended_frames(Transition(0.04), 10), max_blended_frames(Transition(0.04), 10)
(0, 1)
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### looks.transition.xfade_options(transition, `*`, offset, fps=None, first_clip_s=None)

The `xfade` options for this transition — options, not a filter.

`xfade` takes two video inputs, and a compiled fragment in this package
references no input index (rule 20). So the host wires the two streams and
splices these options in; `looks` says what the transition IS.

* **Parameters:**
  * **offset** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – When the transition starts, in the output’s timeline. The host’s
    number, because it depends on how the host laid out its cuts.
  * **fps** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]) – When given, the transition is checked against it — a transition
    that blends nothing is refused rather than emitted.
  * **first_clip_s** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]) – The duration of the stream the transition starts in. When
    given, an offset the clip cannot reach is refused. ffmpeg does NOT
    refuse it: measured on two 1.0 s clips, `offset=1.5` exits 0 and
    blends nothing — a fade in the record and a cut on screen, which is
    the same failure a zero duration is refused for.
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### Examples

```pycon
>>> xfade_options(Transition(0.5, 'circleopen'), offset=2.0)
{'transition': 'circleopen', 'duration': 0.5, 'offset': 2.0}
```

```pycon
>>> xfade_options(Transition(0.02), offset=1.0, fps=25)
Traceback (most recent call last):
...
looks.transition.TransitionError: a 0.02 s transition at 25 fps blends 0
frames...
```


# ai-agents.html.md

# For AI agents

`looks` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Instruction files

Files agents read before working in this repository.

- [`CLAUDE.md`](https://github.com/reeleehq/looks/tree/HEAD/CLAUDE.md): read by Claude Code

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://reeleehq.github.io/looks/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`looks.md`](https://reeleehq.github.io/looks/looks.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://reeleehq.github.io/looks/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-22 03:38 UTC** from commit 6911e8b on branch main, for **looks 0.0.50** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 6911e8b9dfb20a9d94fbfb79ddf3a820cf6cda1d |
| Branch              | main                                     |
| Tags at this commit | 0.0.50                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/reeleehq/looks        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | reeleehq/looks                                                                |
| Run          | 50964210729                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 0e4bf629ae3a990057844fe57294f31e311816fe (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme sphinxawesome_theme) |
| accent        | #006e4a                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.0.50, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/reeleehq/looks && cd looks
git checkout 6911e8b9dfb20a9d94fbfb79ddf3a820cf6cda1d
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


