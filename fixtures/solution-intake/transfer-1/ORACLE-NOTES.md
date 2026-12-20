# Notes on the transfer-1 oracle

- First comparison: 5 of 6 cases matched. In `damaged-record` the harness step flipped the second-to-last byte of the
  stored record, which left it unreadable as JSON, while the oracle (reading RULES.md section 3, "a damaged view still
  lists what the stored record says") listed the record's content. The harness step was changed, not the oracle: it now
  changes one letter of the declared source continuity reason, so the record still parses but no longer matches its
  digest (`cases.json`). The implementation was changed to read a record whose bytes no longer match their hash, so
  that the view can list it. After that all 6 cases matched.
- The reviewer reused the SI11 oracles `01-reorder/a`, `02-address-change/a`, `03-rename/a` and `03-rename/b` for the
  first transfers, without the plan verdicts (the sidecar holds no plans), and computed the S2 -> S3 transfer of the
  `chain` case itself: four carried decisions, three of them carried copies whose `.carried.<S2>` suffix is replaced.
- The reviewer marked one digest `?`: the decision Tyr composes for the judge step on S2, which reappears as a carried
  source. The reviewer's own composition gave
  `36b6263daaa7f601d28d07c074baf6939d4411fbc75a2fb01f10228bdcef2935`, which is the digest Tyr stored. The reviewer
  computed the three S2 carried-copy digests with RFC 8785 and SHA-256; they equal the stored ones.
- Readings the reviewer stated: a status reply that is not `ready` is compared as `{state, schemaVersion}` only; the
  version 2 sidecar of `migrate-v2` is at revision 1; a mapping refusal takes the SI11 checker's code.
- Schema version 4 (C4b-1) made 4 the current version: the three `ready` replies that report `schemaVersion` (the last step of `chain`, and the two status replies of `migrate-v2` after the migration) now expect 4. Nothing else changed.
