# looks.region

A tracked region, compiled to a per-frame condition: the data half of `region`.

The caller holds per-frame boxes (from pose or face landmarks, say); this module
turns them into one ffmpeg expression, true where a pixel is inside the box
that is active at time `T`. It detects nothing and knows no filter but the
expression vocabulary.

A box is `(t, x, y, w, h)`: seconds, then the box as fractions of the frame,
top-left origin (the convention of [`looks.motion`](looks.motion.html.md#module-looks.motion)). Four rules, all of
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

| [`WHOLE_FRAME`](#looks.region.WHOLE_FRAME)   | The whole frame, as a box.   |
|----------------------------------------------------------------|------------------------------|

### Functions

| [`region_condition`](#looks.region.region_condition)(schedule)                         | An expression of `T`, `X`, `Y`, `W`, `H`: 1 inside the active box.       |
|-----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`region_schedule`](#looks.region.region_schedule)(regions, \*[, pad, min_size, ...]) | `(start, end, (x0, y0, x1, y1))` per sample, boxes clipped to the frame. |

### Exceptions

| [`RegionError`](#looks.region.RegionError)   | The region data cannot be honoured.   |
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
