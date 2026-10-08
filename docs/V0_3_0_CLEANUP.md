# v0.3.0 — cleanup and evidence retention

**Date:** October 8, 2026. **Disposition:** cleanup and local evidence archiving completed on `dev`; release preparation remains.

The accepted production source remains exactly `eb824d7`. Cleanup commit
`531d621` only changes documentation and test-temporary ignore rules. No public
API, compatibility alias, regulation mode, threshold, approved profile or
physical runner was removed or modified. The consolidation already completed
by the audit remains the code cleanup: common workflow executor, shared
validators and streamed evidence/statistics. No additional source deletion was
justified by the final inventory/reference review.

## Completed

- README/roadmap/operator/validation status reconciled with the October 8
  scoped physical acceptance; historical baselines retain their dates.
- `.codex_tmp/` and `.test-tmp/` now explicitly ignored. README tests use one
  dedicated repository temporary directory with the approved playground fallback.
- Local documentation links, example references and changed-file diff hygiene
  checked. Candidate source/tests/package metadata remain identical to the
  physically accepted commit.
- [Verified archive](../archives/v030-audit-validation-20261008/README.md)
  contains 774 payload files, nine CAN captures, all campaign reviews and
  diagnostic context, and the exact candidate source snapshot. Every extracted
  payload's size/SHA-256 and ZIP CRC were checked; no divergence.
- Original evidence preserved. Volatile service ownership and bytecode excluded
  from the archive; task-specific scratch scripts and extraction removed after
  verification. Existing stable-checkout local folders and environments retained.

The last full candidate suite remains **279 passed, 2 hardware skips in
156.73 s**, including 41 audit regression cases. No production/test code changed
after that result; archive and documentation checks are the appropriate
validation for this batch. No new physical acceptance claim is introduced.

## Release work remaining

1. Prepare v0.3.0 notes and publishable limitations, reconcile version metadata
   and banner, verify the installed wheel in 32/64-bit environments and perform
   final Monitor UI review.
2. Integrate dev into main while preserving main's pre-existing documentary
   changes; validate the final artifact and retain the relation to `eb824d7`.
3. With publication authorization, tag/push/release and upload the evidence ZIP
   with its checksum. The local archive is intentionally not stored as a Git
   binary; its publication/backup remains separate from the tracked inventory.

M6.5 stays excluded. No merge, version bump, hardware connection, push, tag or
publication occurred during cleanup and archiving.
