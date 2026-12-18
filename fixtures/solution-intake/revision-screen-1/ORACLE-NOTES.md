# Oracle notes

`oracle.json` was written by a separate reviewer from `RULES.md`, `cases.json`, the rules and oracles of `../transfer-1`,
`../revision-1.1.0`, `../sidecar-1`, `../sidecar-2` and `../explore-1`, and the fixture documents, without reading the
implementation. Every digest could be read from the documents, so the oracle has no `?` entries.

First comparison: 4 of 5 cases matched.

- `review-damaged`, step 4. The reviewer wrote 409 `sidecar.set-damaged` and named this as a point where the rules were
  unclear to them. The harness changes a stored decision, not a document of the set, so the set's documents still hold
  and only its review record is damaged. RULES.md section 1 refuses with 409 only when the documents no longer hold, and
  reports a damaged review record as `blocked: "sidecar.set-damaged"` in a 200 reply; `../explore-1` treats a damaged
  review record the same way (its `kepware-review-damaged` case replies 200). The expected reply was corrected to that
  and carries a note. Nothing else was changed.
