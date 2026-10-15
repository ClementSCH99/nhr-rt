# Validation sessions and audit archives

Archives are organized by validation session. Each session directory contains
its index and SHA-256 list; large ZIPs are ignored by Git and published or
backed up separately. A Git clone alone does not include the raw evidence ZIPs.

| Session | Evidence availability |
|---|---|
| [2026-08-17 — Session 2, read-only](validation/2026-08-17-session2/README.md) | Historical release asset; checksum retained |
| [2026-08-17 — Session 3A](validation/2026-08-17-session3a/README.md) | Historical release asset; checksum retained |
| [2026-08-17 — Session 3B](validation/2026-08-17-session3b/README.md) | Historical release asset; checksum retained |
| [2026-08-18 — Session 3C](validation/2026-08-18-session3c/README.md) | Historical release asset; checksum retained |
| [2026-08-18 — Session 4](validation/2026-08-18-session4/README.md) | Full diagnostic chronology published historically |
| [2026-08-19 — Session 5](validation/2026-08-19-session5/README.md) | Historical release asset; checksum retained |
| [2026-08-19 — Refactor acceptance](validation/2026-08-19-refactor/README.md) | v0.2.0 release asset; checksum retained |
| [2026-08-25–27 — Phase 2, M1–M4](validation/2026-08-25-phase2/README.md) | Accepted narratives; raw evidence intentionally removed at historical closeout |
| [2026-10-15 — v0.3.0 final integration/release](validation/2026-10-15-release/README.md) | Final package/evidence hashes and release verification |
| [2026-10-09 — v0.3.0 package preparation](validation/2026-10-09-package/README.md) | 279 tests; isolated 32/64-bit installs; Monitor QA; local artifacts, not published |
| [2026-10-08 — v0.3.0 physical acceptance](validation/2026-10-08-v030/README.md) | Local verified ZIP, 9 runs + recovery, original evidence retained; not published |

## Audit and documentation history

- [v0.3.0 audit, corrections and closeout](audit/v0.3.0/README.md).
- [2026-08-19 documentation history](history/2026-08-19-documentation/README.md).

The October 9 reorganization preserves existing ZIP bytes and checksums.
Markdown links were rebased; original October 8 documents also remain inside
the unchanged v0.3.0 evidence ZIP. Failed diagnostic evidence is retained when
it explains a fix or recovery; only explicitly accepted runs count as acceptance.
Current status belongs in the living [validation index](../docs/VALIDATION.md).


The [v0.3.0 release](https://github.com/ClementSCH99/nhr-rt/releases/tag/v0.3.0)
retains the final package and October 8/9 evidence ZIPs. Original session
metadata remains dated; use the October 15 release session for final assets.
