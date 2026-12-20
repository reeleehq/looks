# About this build

This documentation was built on **2026-12-20 16:41 UTC** from commit 96a521b on branch main, for **looks 0.0.49** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.49) is ahead of the latest release on PyPI (0.0.48): these docs describe unreleased code.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 96a521b30fa30981a3b6a2e17df52f6aeadee9b1 |
| Branch              | main                                     |
| Tags at this commit | 0.0.49                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/reeleehq/looks        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | reeleehq/looks                                                                |
| Run          | 50651355181                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | af21579e21657e0e2282ad0c2b9d4e34108de187 (in the history of the built commit) |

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

Latest release: 0.0.48, older than the documented version (0.0.49).

## Reproduce

```bash
git clone https://github.com/reeleehq/looks && cd looks
git checkout 96a521b30fa30981a3b6a2e17df52f6aeadee9b1
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
