# Revision transfers in the sidecar (P4-F B4a)

The SI11 rules (`../revision-1.1.0/RULES.md`, identityRule `si11-1`) decide, document by document, which review work
over a snapshot S1 still applies to S2, a later revision of the same source. Stage A computed and checked that record
but stored nothing. B4a stores it in the sidecar, copies the carried decisions onto S2's chain, and lets the chain go
on: work on S2 (carried copies and new decisions) transfers to S3 by the same rules. These rules are written before the
implementation; `../sidecar-2/RULES.md` (writes, CAS, idempotency, damage) applies unless said otherwise.

## 1. Schema version 3

Schema version 3 adds one immutable table of transfers: each row holds the `review-transfer` document's bytes, its
digest, the S1 and S2 snapshot digests and the sidecar revision that stored it. Status reports `schemaVersion` 3.
`PUT /api/interpretations-migrate` now takes a version 1 or version 2 sidecar to version 3: it first saves a backup named
`v<old>-r<revision>-<12 hex>.sqlite3`, then adds what is missing, and the revision increases by one. A backup is
restorable only when it has the current schema version, as before.

## 2. Transfer

`PUT /api/interpretations-transfer` with
`{sidecarId, expectedRevision, idempotencyKey, fromDigest, toDigest, declaration}`, where `declaration` is exactly
`{sourceContinuity, mappings, retired}` as in a SI11 transfer input (the reviewer's statement that S2 continues S1's
source, the reviewer's renames, and the S1 keys the reviewer saw retired).

Checks, in this order, after the common checks of a keyed write (state, shape, sidecar id, key, revision):

| check | refusal |
| --- | --- |
| `fromDigest`, `toDigest` strings and different; `declaration` an object with exactly those three keys, `mappings` and `retired` lists | 422 `sidecar.request` |
| both snapshots stored | 422 `sidecar.set-unknown` |
| both sets whole: integrity and review `ok` | 409 `sidecar.set-damaged` |
| no transfer into S2 stored yet | 409 `sidecar.transfer-exists` |
| S2 has no decisions yet (the carried copies must start its chain) | 409 `sidecar.transfer-target-reviewed` |
| the SI11 transfer computed and its record checked (`check_transfer`) | 422 with the intake or `transfer.*` code |

The S1 inputs are what the sidecar holds for S1: the stored decision chain in order, the stored assessments in order,
no conversion plans (the sidecar holds none). `workspace` in the record is `null` for the same reason.

The record is the `review-transfer` document of editor contract 2.1.0: id `tyr/transfer/<S1 digest 12>-<S2 digest 12>`,
version `1.0.0`, body as the SI11 rules compute it from the stored documents and the declaration. Every decision with
verdict `carried` is copied onto S2 by the SI11 rules (`carried` list order), with one change: a copy's id is the S1
decision's id with any trailing `.carried.<12 hex>` removed, then `.carried.<S2 digest 12>` appended, so a decision
carried over several revisions keeps one suffix and the id never grows.

One write: the record and the copies are stored and the revision increases by one. The reply is
`{revision, transfer: <pin of the record>, carried: [{from: <pin>, to: <pin>}], verdicts}` where `verdicts` is the
record's verdict list reduced to `{kind, id, verdict, target, reasons: [codes]}` (`kind` and `id` of the S1 document,
reasons as codes only, in the record's order).

## 3. Reading transfers

`PUT /api/interpretations-transfers` with `{snapshotDigest}` (read only; 422 `sidecar.request` for another shape, 422
`sidecar.set-unknown` for an unknown snapshot) returns `{snapshotDigest, incoming, outgoing}`: `incoming` is the view of
the transfer into this snapshot or `null`; `outgoing` the views of transfers from it, in storage order. A view is
`{transfer: <pin>, from: <S1 snapshot pin>, to: <S2 snapshot pin>, sidecarRevision, integrity, carried, verdicts,
reReview}`:

- `integrity` is `ok` when the stored record is still what the rules compute from the stored documents of both sets
  (checked again on every read) and `damaged` otherwise; a damaged view still lists what the stored record says.
- `carried` and `verdicts` as in the transfer reply.
- `reReview` is the work the transfer leaves for S2: every verdict other than `carried` and `reusable`, as
  `{kind, id, verdict, target: {type, toId}, reasons: [codes]}` in the record's order. A `re-review` or `stale` entry
  names the S2 item whose evidence or dependencies changed; `needs-mapping` asks for a reviewer mapping; `orphaned`
  has no S2 target.

## 4. Chains

After a transfer S1→S2, S2's chain starts with the carried copies; decisions made on S2 (`judge` or a stored decision)
follow them. A transfer S2→S3 takes S2's whole chain and assessments as its inputs, as for any S1. The review report
of S2 shows carried copies like any other decision.

## 5. Not here

The revision screen and the comparison entry points (B4b); conversion plans in the sidecar; how Bifrost reflects a
transfer; reappearing keys and Mimir stable id hints.
