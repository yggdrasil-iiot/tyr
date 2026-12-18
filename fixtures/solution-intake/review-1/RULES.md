# Judging on the screen and the review report (P4-F B2b)

Two editor HTTP API operations over a snapshot set stored in the interpretation sidecar (`../sidecar-2/RULES.md`):
`judge` writes a review decision that Tyr composes from the reviewer's input, and `report` returns the single review
report model that the screen and every returned file (B3) are projections of. Written before the implementation; the
only input of the expected results in `oracle.json`.

## 1. Judge

`PUT /api/interpretations-judge` with

```
{"sidecarId", "expectedRevision", "idempotencyKey", "snapshotDigest", "target": {"type", "id"}, "decision",
 "reviewer", "reason", "evidenceRefs", ["proposedCorrection": {"field", "value"}]}
```

Checks, in this order:

1. State, request shape and keyed-write order as for a decision (`../sidecar-2/RULES.md`): sidecar state `ready`
   (409 `sidecar.<state>`); exactly these keys (`proposedCorrection` optional) with `sidecarId`, `snapshotDigest`,
   `reviewer`, `reason` strings, `expectedRevision` a non-negative integer, `idempotencyKey` as for every keyed write,
   `target` an object with exactly `type` and `id` strings, `evidenceRefs` a list of strings, else 422
   `sidecar.request`; then sidecar id (409 `sidecar.id-mismatch`), key (a known key with the same request returns the
   stored reply; with another request 409 `sidecar.key-reused`), revision (409 `sidecar.stale`); then the set as for a
   decision (422 `sidecar.set-unknown`, 409 `sidecar.set-damaged`).
2. Tyr composes the document: kind `review-decision`, contract version `2.0.0`, id
   `tyr/review/<first 12 characters of the snapshot digest>/<n>` where `n` is the number of decisions already stored
   about this snapshot plus one, written as four digits (`0001`), version `1.0.0`, body with `snapshotRef` the
   snapshot's pin, the given `target`, `decision`, `reviewer`, `reason`, `evidenceRefs` and `proposedCorrection` (when
   given), `evidenceBasis` `declared-by-reviewer`, `decidedAt` the server's UTC time at whole seconds, and
   `previousDecisionDigest` the digest of the last stored decision about this snapshot or `null`.
3. The document is checked exactly as a decision sent whole would be (the contract schema, then the chain and target
   rules); a violation is 422 with its code (for example `contract.schema` for a decision value outside the contract
   or a `needs-correction` without `proposedCorrection`, `editor.target-missing` for a target not in the snapshot).
4. It is stored as a decision: the revision rises by one. The reply is `{"revision", "snapshotDigest", "document"}`
   where `document` is the decision's pin (`kind`, `id`, `version`, `digest`).

The request digest of the idempotency key covers every request field except the time, so a retry with the same key
and request returns the first reply even when the clock has moved.

## 2. Issues of an endpoint

The issues of an endpoint are taken from its closure (`docs/P4-F-CLOSURE.md`) and from the unresolved items that
touch it (`../explore-1/RULES.md` section 2). Each issue is identified by a target `{"type", "id"}`:

| source | target |
| --- | --- |
| reason `unresolved-issue` | `{"type": "issue", "id": ref}` |
| reasons `access-unknown`, `edge-missing`, `edge-ambiguous`, `edge-external-required`, `edge-unsupported` | `{"type": "edge", "id": ref}` |
| reasons `unexplained-leaf`, `depth-limit` | `{"type": "node", "id": ref}` |
| reason `evaluation-cycle` (ref is the cycle's node ids joined by commas) | `{"type": "node", "id": first id of ref}` |
| a touching unresolved item | `{"type": "issue", "id": issueId}` |

Issues are unique by target; an issue lists the sorted, distinct `codes` that produced it (`"unresolved"` for a
touching item that is not also a reason). Issues are sorted by type (`issue`, `edge`, `node`) and then id.

The status of an issue is the `decision` value of the last stored decision, in chain order, whose target is equal to
the issue's target; `open` when there is none. A decision never changes the closure, its completeness or the items:
judging records the reviewer's view beside the interpretation.

The review state of an endpoint is `no-issues` when it has no issue; otherwise `open` when any issue is `open`;
otherwise `held` when any issue is `hold`, `needs-evidence` or `needs-correction`; otherwise `settled` (every issue is
`confirm`, `intended-exception` or `refers-elsewhere`).

## 3. Report

`PUT /api/interpretations-report` with `{"snapshotDigest": d}`. Read only, like exploration. Checks: state (409
`sidecar.<state>`), exactly that key with a string (422 `sidecar.request`), the set (422 `sidecar.set-unknown`, 409
`sidecar.set-damaged` for damaged bytes), and the review history: a set whose `review` is `damaged` gives 409
`sidecar.review-damaged` (a report is never made from a history that no longer holds).

```
{"snapshot": pin, "bundle": pin, "profile": pin, "revision", "coverage",
 "summary": {"endpoints", "noIssues", "open", "held", "settled", "unresolved", "unresolvedOpen", "decisions"},
 "endpoints": [endpoint...], "unresolved": [item...], "decisions": [decision...]}
```

- `snapshot`, `bundle`, `profile`: the set's pins (`kind`, `id`, `version`, `digest`); `revision` the sidecar revision
  read; `coverage` the snapshot's coverage.
- `endpoints`: the final tags (`../explore-1/RULES.md` section 3) together with every endpoint that has a stored
  assessment, sorted by `nodeId`, each
  `{"nodeId", "nativeId", "completeness", "reasons", "reviewState", "issues", "assessment"}`: `completeness` and
  `reasons` of its closure as in exploration, `issues` each `{"target", "codes", "status"}`, `assessment` `null` or
  the current stored assessment of the endpoint as `{"digest", "axes"}` with `axes` mapping each axis name to its
  `status`.
- `unresolved`: every unresolved item of the snapshot, sorted by `issueId`, each `{"issueId", "code", "reason",
  "status", "endpoints"}`: `status` as for an issue with target `{"type": "issue", "id": issueId}`, `endpoints` the
  sorted `nodeId`s of the report's endpoints that the item touches.
- `decisions`: every stored decision about the snapshot in chain order, each `{"digest", "id", "target", "decision",
  "reviewer", "reason", "decidedAt", "evidenceRefs"}` plus `proposedCorrection` when the decision has one.
- `summary`: `endpoints` the number of report endpoints; `noIssues`, `open`, `held`, `settled` the number of
  endpoints in each review state; `unresolved` the number of unresolved items and `unresolvedOpen` how many of them
  are `open`; `decisions` the number of stored decisions.

No field other than those named is returned; locators and stored bytes are left to exploration.
