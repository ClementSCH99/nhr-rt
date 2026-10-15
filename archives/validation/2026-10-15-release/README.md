# v0.3.0 final integration and release — October 15, 2026

Publication authorized by the operator. This session records final integration
and packaging of the accepted candidate. Final release assets are retained at
[GitHub v0.3.0](https://github.com/ClementSCH99/nhr-rt/releases/tag/v0.3.0).

The physical candidate remains `eb824d7`; instrument behavior is unchanged,
apart from the service banner identifying version 0.3.0. The October 8 physical
and October 9 package/Monitor sessions retain their exact scopes and limits.
Final artifact provenance and checksums accompany the release; earlier package
hashes are historical and are not the newly rebuilt release artifacts.

Main's pre-existing documentation was preserved in local stash
`d57b6ee1421b4c91ccb90a754c3195d918f1346b`, and its content was checked against
the retained `b8d34d6` baseline. No approved profile or raw evidence was removed.

Final integrated software suite: **279 passed, 2 hardware-gated skips in
170.38 s**. Syntax and diff checks passed. [Software check record](software-checks.json).
Final artifacts are rebuilt from the release source and checked before tagging. No physical NHR/IVI/CAN operation
is part of this integration session.


## Final artifact verification

The [final package checks](package-checks.json) record wheel/sdist creation from
Git commit `678e15bd36b33624ff80b1e15f219b0a48510b5b`, isolated 32/64-bit installs, all seven CLI help
commands, packaged assets and simulated service/Monitor HTTP. The sdist
rebuilds an identical wheel payload. No physical operation was performed.
The final tag may add this validation record; it does not change package inputs.

[Asset checksums](SHA256SUMS.assets.txt) cover the wheel, source distribution,
unchanged October 8 physical/October 9 QA ZIPs and the October 15 validation ZIP.
The release additionally includes `release-provenance-v0.3.0.json` (source/tag
relationship) and `SHA256SUMS-v0.3.0.txt` for all downloadable payloads.
Earlier prepared-package hashes remain valid only for their dated artifacts.
