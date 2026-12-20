# Oracle notes: wire 2.29.0 interpretation evidence (D1a)

`oracle.json` was written by a separate reviewer from `RULES.md`, `cases.json`, the two valid bundles, the 2.29.0 and 1.1.0 schemas and section 4 of the 2.16.0 conversion-plan rules, with its own hashing, RFC 8785 and schema code. It did not read `backend/`, `scripts/` or any other oracle.

## First comparison

- Scenarios: both matched. The reviewer recomputed each plan's workspace SHA-256 from the carried documents and the bundle's wire files, and it equals the conversion plan's `basis.workspace` and the manifest's `planBasis.workspace`. `unconfirmed`, the number of plan inputs and decisions, the case ids, the statuses and the mapping id matched.
- Cases: 12 of 20 matched. The other 8 came from two gaps in the rules:
  - A manifest the schema refuses: the rules did not say whether it still counts for the envelope check. Now it takes no part, so step 1 also reports `interpretation-evidence.cardinality`. This changed 7 cases.
  - A manifest that says `2.28.0` inside a 2.29.0 proposal: the rules did not say which schema checks it. Now a document is checked against the schema of its own `schemaVersion`. This changed 1 case.
- The same reviewer changed only those 8 entries; the other entries were left as they were.

The reviewer also reported smaller ambiguities that changed no result: subject fields read from the manifest, an evidence pin matched by id and version, and a `copy` added as a proposal entry. The rules now state each of them.

## After fault injection

The first fault run missed 7 of 27 faults. Six new cases were added: `d0-manifest`, `proposal-2-27-0`, `artifact-hash`, `data-changed`, `decision-pin-hash` and `pin-hash-and-digest`. The same reviewer wrote entries for only those six and left the existing entries unchanged; all six matched on the first comparison. While reading the 2.28.0 schema for these cases, the reviewer also confirmed its earlier reasoning for `manifest-2-28-0`.

The case `proposal-2-27-0` showed that the separate envelope branch for proposals before 2.28.0 could never run: their schema already refuses the manifest kind. That branch was removed, and its fault was dropped from the list.

## Result

26 cases and 2 scenarios. Every case and every scenario fact matches. Fault injection caught 25 of 26 faults. The remaining fault skips unconfirmed `validity` members. It does not change any output, because no member of `validity` is unconfirmed in either merged semantic context, so it is recorded as equivalent for these fixtures.
