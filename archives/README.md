# Validation evidence archives

ZIP files are intentionally ignored by Git to keep generated measurements out
of repository history. Evidence through Session 5 is published in the
[validation-2026-08-19 GitHub release](https://github.com/ClementSCH99/nhr-rt/releases/tag/validation-2026-08-19).
The refactor acceptance archive is published with the
[v0.2.0 release](https://github.com/ClementSCH99/nhr-rt/releases/tag/v0.2.0).
The tracked checksum file allows verification after download.

## v0.3.0 audit and physical acceptance — 2026-10-08

[Local verified archive](v030-audit-validation-20261008/README.md):
`v030-audit-validation-20261008.zip`, 19,468,465 bytes, 774 payload files.
It retains the nine accepted physical runs on candidate `eb824d7`, watchdog
recovery, explanatory diagnostic attempts, approved inputs, nine CAN captures,
hash-matched decoding inputs, code snapshot and audit/closeout documentation.
Originals remain in place. This archive has not been published; its ZIP is
ignored by Git and must accompany the tracked inventory as a separate asset.

SHA-256: `7bfbed485e5d4ee871807058215b858291b21979a0caa8a625a0306375b2dc0f`.
The [inventory](v030-audit-validation-20261008/manifest.json) preserves member
hashes/paths and the [verification](v030-audit-validation-20261008/verification.json)
records independent extraction. Earlier archive/retention rules below describe
their historical campaigns, not deletion of this campaign's original evidence.

## Expansion Phase 2 — 2026-08-25 to 2026-08-27

The tracked directory
[`phase2-physical-validation-20260825`](phase2-physical-validation-20260825/README.md)
contains the archived Milestones 1–4 validation plan, the campaign chronology
and the Tier N/E closeouts. The campaign finished with `PASS` dispositions for
T0, A1–A6, B1–B5, C0–C6 and Z1 within the reviewed configurations.

Closeout intentionally removed the generated CSV/JSON runs, approved local
profiles, local hardware configuration and one-off runner scripts. The retained
Markdown records preserve the decisions, run IDs, digests, key measurements,
deviations and validation boundary without keeping about 32 MB of transient
bench output in the working repository.

| Archive | Retained evidence |
|---|---|
| `documentation-history-20260819.zip` | Historical roadmap, implementation guides and accepted Session 4/5 narratives before product-documentation cleanup |
| `session2-readonly-acquisitions-20260817.zip` | Two long read-only NHR CSV acquisitions from Session 2 |
| `session3a-validated-20260817.zip` | Final approved 3A run `20260817T200404Z` |
| `session3b-validated-20260817.zip` | Final approved 3B run `20260817T204115Z` |
| `session3c-validated-20260818.zip` | Disabled connection-loss preflight `20260818T175945Z` and final active run `20260818T180011Z` |
| `session4-validated-20260818.zip` | Full Session 4 chronology: 22 reports, 15 CSV files and five approved local profiles |
| `session5-validated-20260819.zip` | Full Session 5 chronology, approved profiles, dynamic CSV inputs, reports and measurement CSV files |
| `refactor-acceptance-20260819.zip` | Final five-stage hardware acceptance of commit `1a08bc6`, including approved inputs, global/per-stage CSVs, report and operator-confirmed summary |

Failed, superseded and empty runs are normally not archived. Session 4 is kept
as a complete exception because its diagnostic runs document the current
settling-time, signed-counter and timeout-boundary behavior. Runner scripts
recreate their normal result directories when future tests are executed.
The corresponding historical narratives are included in
`documentation-history-20260819.zip`.

## SHA-256

```text
C08C7B42B86251F0385D1219819506331A144050595E64A27088048870D083AC  documentation-history-20260819.zip
20CA6FDC321E1B3B60BE919E42BBB1D9D4B6A793E52456A912FE7F1D4A8764A7  session2-readonly-acquisitions-20260817.zip
4D270A876678F6AA13E9DC6AF44E95ECC86A2EEDA682BA37ED04EDC60E4034F2  session3a-validated-20260817.zip
25B4A98A3664472B55E17C22DDE58AA89BF38E8B1E8D625CD3C421DF05B361AD  session3b-validated-20260817.zip
54631589676256AAAB47D395EECA9EC3784068C90DA8A1CEB9545EFBCA61FC96  session3c-validated-20260818.zip
3E7C11C33AA8C3A5E8696CD8A8A26B6A2B0781E20AC9C606846C8FFDB5F18D72  session4-validated-20260818.zip
01C42FD119DB72B67C8F89AD1F24236D878832132CE817CB3FCAABE28B810178  session5-validated-20260819.zip
8925C8C158CD499022B14509D990B7D8B137EEDB95F5A68A12684254079FD3CB  refactor-acceptance-20260819.zip
```
