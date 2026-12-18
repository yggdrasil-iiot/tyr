# Oracle notes: editor 2.14.0 object templates

- `oracle.json` was written by a separate reviewer from `RULES.md`, `cases.json`, the schemas, the rules of the pinned 2.9.0 and 2.8.0 documents and the fixture files. The reviewer did not read `backend/` or `scripts/` and used Python only to recompute digests and compare fixture files.
- First comparison with the implementation: 62 of 62 matched (24 checks, 32 evaluations, 6 comparisons). Nothing in the oracle was changed afterwards.
- The reviewer flagged points the rules had left implicit. None changed an answer:
  - whether the frame step still runs when a rule is blocked (`frame-skew-read-slot`: the reviewer answered both reasons, as the implementation does);
  - how a slot left out counts in the frame (it has no time);
  - that a slot read only by a rule is checked by the rule, not by the slot step.
  `RULES.md` section 4 step 5 now states all three.
- Other assumptions the reviewer recorded and the rules support: the record context's `maxAgeMs` is the age limit of a minuend slot; a pin is compared with the part's stored digest, so a part changed after its digest fails its own check (`part-invalid`: `digest.mismatch`); in a comparison, renaming applies to object keys as well as values.
- Fault injection then found three faults that no case caught: a slot quality other than `good` ignored, the age limit made inclusive, and the record's time left out of the frame. Three cases were added (`completed-bad-quality`, `completed-at-age-limit`, `record-frame-skew`), and the same reviewer wrote their entries without changing any other. All 65 entries match.
