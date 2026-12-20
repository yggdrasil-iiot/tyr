# Oracle notes, sidecar schema version 1

`oracle.json` was written by a separate author from `RULES.md`, `cases.json` and the fixture documents only, without
reading the implementation. First comparison: 24 of 26 cases matched. The two differences were in the case
definitions, not in the rules or the implementation, and were settled as follows.

1. `not-json`: the mutation `truncate` removed the last byte. The snapshot file ends with a newline, so the result
   was still valid JSON and the import succeeded. The mutation now keeps the first half of the bytes; the expected
   result (422 `json.invalid`) is unchanged.
2. `newer-schema`: the output format given to the oracle author asked for the state only on a non-ready status,
   while RULES.md section 2 says a `newer`, `older` or `foreign` reply also has `schemaVersion`. RULES.md decides:
   `schemaVersion: 2` was added to that step. The author had already added it on the `foreign` step of
   `moved-pair` and noted the conflict.

The author's other notes (check order inside the intake check, stored reply on a retry, revision after a refused
import) agree with the rules as written and needed no change.

Schema version 2 (B1b) made 2 the current version, so `newer-schema` now rewrites the recorded version to 99 instead of
2, which is newer under both versions; the expected `schemaVersion` of that step became 99. A sidecar created by the current editor records the current
schema version, so the `foreign` step of `moved-pair` now expects `schemaVersion: 2`. Nothing else changed.

Schema version 3 (B4a) adds revision transfers; the `foreign` step of `moved-pair` now expects `schemaVersion: 3`.
Nothing else changed.

Schema version 4 (C4b-1) adds editor and wire documents; the `foreign` step of `moved-pair` now expects `schemaVersion: 4`.
