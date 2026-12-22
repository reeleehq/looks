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
