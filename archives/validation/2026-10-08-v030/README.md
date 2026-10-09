# v0.3.0 — audit and physical validation archive

**Date:** October 8, 2026. **Status:** locally archived and verified; not published.

The evidence ZIP is [`v030-audit-validation-20261008.zip`](v030-audit-validation-20261008.zip),
19,468,465 bytes (about 19.5 MB). ZIPs remain ignored by Git; this directory
tracks the inventory, checksum and verification result. Preserve the ZIP itself
as a separate release asset or backed-up file; a Git clone alone does not contain it.

- Physically accepted code: `eb824d798082210eaeb07ec5f7890f1573803ba6` (`dev`).
- Audit closeout: `16c693e`; documentary cleanup snapshot: `531d621`.
- Original evidence root: `nhr-rt/approved/v030-validation`.
- Archive SHA-256: `7bfbed485e5d4ee871807058215b858291b21979a0caa8a625a0306375b2dc0f`.
- [Full member inventory and run/capture mapping](manifest.json),
  [checksum](SHA256SUMS.txt), [verification result](verification.json).

## Retained content

| ZIP path | Content |
|---|---|
| `qualification-suite/` | Approved runner suite, profiles/configuration, nine accepted runs, watchdog recovery, operator answers, review files, copied preflight/run measurements and logs. Three pre-fix nominal attempts and an incomplete recovery remain diagnostic context, not accepted runs. |
| `can/` | Nine independent CAN captures: CSV, NDJSON and source manifests. |
| `can-decoding/` | DBC and CAN-PY profile copied only after matching the hashes recorded by the capture manifests. |
| `candidate-source.zip` | `git archive` of the exact accepted NHR-RT commit, including production code and regression tests; Git ZIP comment identifies the commit. This is a source snapshot, not the future v0.3.0 wheel. |
| `closeout-docs/` | Roadmap, architecture/operations/validation guides, original audit and probes, corrections, closeout and integrity review snapshot. |
| `INDEX.json` | Same inventory as tracked `manifest.json`, with original paths, archived relative paths, sizes, SHA-256 and run/capture mapping. |

The ZIP contains 774 payload files plus `INDEX.json`, totalling 282,425,074
uncompressed payload bytes. Original JSON/CSV/configuration bytes are retained:
absolute paths and original `PENDING_REVIEW` forms are not rewritten. Use the
relative paths in the index to locate extracted copies; `validation.json` /
`validation.md` and `ACCEPTANCE.md` determine the accepted scope.

Original evidence and CAN captures remain in place. Volatile `service-owner.json`
and Python bytecode are excluded. Stable `main`, unrelated local environments
and older validation archives were not cleaned or replaced.

## Scope and limits

The nine run IDs and their scopes are in the inventory and the
[audit closeout](../../audit/v0.3.0/V0_3_0_AUDIT_CLOSEOUT.md). Watchdog recovery is a
second review of the same interrupted run, with independent CAN/operator
acceptance; no missing final report or hardware verification is reconstructed.
Synthetic source scope, unqualified electrical timing/thermal channel and COM
interruption limits remain unchanged. Failed diagnostic evidence is retained
because it explains the snapshot-acknowledgement correction and recovery process.

CAN source sizes were checked against the capture manifests. All source hashes
were recorded at archiving; the nominal capture's prior observed hashes were
also matched. This does not turn a size-only historical capture manifest into a
historical SHA-256 attestation for the other captures.

## Verify after copying or downloading

From this directory, check the outer ZIP:

```powershell
$expected = (Get-Content .\SHA256SUMS.txt).Split(' ')[0]
$actual = (Get-FileHash .\v030-audit-validation-20261008.zip -Algorithm SHA256).Hash
if ($actual -ne $expected) { throw 'Archive checksum mismatch' }
```

The recorded verification extracted the ZIP into a fresh directory under
`C:\.codex-playground\nhr-rt-v030-cleanup`, checked all 774 files against the
inventory (size and SHA-256), checked ZIP CRCs and the nested candidate source
commit, then removed the temporary extraction. No hardware connection occurred.

To reproduce full member verification without writing temporary files, run
this Python snippet with the project interpreter from this directory:

```python
import hashlib
import json
import zipfile
from pathlib import Path

inventory = json.loads(Path("manifest.json").read_text(encoding="utf-8-sig"))
with zipfile.ZipFile(Path(inventory["archive"])) as archive:
    assert archive.testzip() is None
    assert json.loads(archive.read("INDEX.json")) == inventory
    expected_names = {item["path"] for item in inventory["files"]} | {"INDEX.json"}
    assert set(archive.namelist()) == expected_names
    assert len(archive.namelist()) == len(expected_names)
    for item in inventory["files"]:
        digest = hashlib.sha256()
        count = 0
        with archive.open(item["path"]) as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                count += len(chunk)
        assert count == item["size_bytes"]
        assert digest.hexdigest() == item["sha256"]
print("Archive inventory verified")
```


## Session directory — October 9

The ZIP and its metadata were moved together into this session directory.
The ZIP bytes and SHA-256 are unchanged; historical source paths in the index
remain unchanged. Audit narratives are now under `archives/audit/v0.3.0/`.
