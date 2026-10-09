# v0.3.0 package preparation — October 9, 2026

**Status: prepared on dev; not published or merged.**

The [release notes](../../../CHANGELOG.md) record scope and limitations.
Physical acceptance remains tied to `eb824d7`; production code differs only by
the service banner. Packaging metadata is 0.3.0. Archive relocation and the QA
output directory do not change instrument behavior. The
[physical session](../2026-10-08-v030/README.md) keeps its unchanged ZIP hash.

## Checks

- Full 32-bit software suite: **279 passed, 2 hardware-gated skips in 192.00 s**.
- `compileall`, local documentation links and diff hygiene passed.
- Final wheel installed with `--no-index --no-deps` in isolated 32/64-bit venvs.
  Imports resolved to those venvs; metadata reports 0.3.0; all seven CLI help
  entry points passed in each environment.
- Packaged HTML/JS/CSS, simulated service HTTP/banner and Monitor HTTP passed
  in both environments. Optional physical IVI dependencies were not installed
  in these clean core-package venvs; the existing project IVI interpreter's
  32-bit/comtypes/package resolution was checked without connecting hardware.
- Source distribution includes examples/fixtures and guides; rebuilding it
  produced a wheel with identical file contents to the tested wheel.
- Edge headless acceptance passed for running/latched/offline fixtures; all
  three screenshots were inspected (1440 and 1100 pixel layouts).
- No physical NHR, IVI or CAN connection occurred.

## Local artifacts

Artifacts are in `dist/v0.3.0/` (ignored by Git). The
[package checksum list](SHA256SUMS.package.txt) and [checks](checks.json) are
tracked here; the binaries must be retained/uploaded separately.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `nhr9300-0.3.0-py3-none-any.whl` | 130285 | `3cf7fae405d432902e162af8868c9de95c3c33ad906cfa149854353418cb5789` |
| `nhr9300-0.3.0.tar.gz` | 217202 | `0b2c264e96e2c5fb1ac04ee1b59fda3cb2f9692835f2cea3434e276b994823ea` |

The local [QA ZIP](v030-package-qa-20261009.zip) contains the checks and
screenshots; its [checksum](SHA256SUMS.qa.txt) is tracked. Large/generated ZIPs
are ignored. `checks.json` records individual screenshot hashes.

Remaining: controlled integration into main preserving its existing local
documentation, final artifact/tag provenance, then explicitly authorized
push/tag/release and upload of the package and evidence assets. No extra
physical campaign is required for the version/banner-only change.
