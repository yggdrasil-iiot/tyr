# Interpretation sidecar, schema version 2 (P4-F B1b)

Schema version 2 keeps every rule of `../sidecar-1/RULES.md` (location, binding, start, import, sets, isolation) with
the changes below. It adds review decisions and endpoint assessments about stored snapshots, backup and restore, and
the explicit migration of a schema version 1 sidecar. These rules are written before the implementation and are the
only input of the expected results in `oracle.json`.

## 1. Changes to schema version 1

- A new sidecar is created with schema version 2. `newer` means a schema version greater than 2, `older` less than 2.
- The state order is `absent`, `damaged`, `newer`, `foreign`, `older`, `ready`: a copied or moved version 1 sidecar is
  `foreign`, not `older`, so it is never migrated in place of another workspace's.
- A `ready` reply also has `backups` (section 5), and each set in `sets` also has
  `decisions` (the stored decisions about its snapshot, chain order, each a pin), `assessments` (stored assessments
  about its snapshot, in storing order, each `{"pin", "endpoint", "current"}`) and `review` (`"ok"` or `"damaged"`).
  `endpoint` is the assessment's `endpoint.nodeId`; `current` is true for the last stored assessment of each endpoint.

## 2. Decisions

`PUT /api/interpretations-decision` with
`{"sidecarId": s, "expectedRevision": n, "idempotencyKey": k, "snapshotDigest": d, "document": b}`, `b` the base64
of the bytes of one review decision.

Checks, in this order; the first failing check decides the reply:

1. State `ready`, else 409 `sidecar.<state>`.
2. Request shape: exactly these keys; `snapshotDigest` a string; `document` valid base64 of 1 to 524288 bytes; the
   other keys as for import. Else 422 `sidecar.request`.
3. `sidecarId` equal, else 409 `sidecar.id-mismatch`.
4. Idempotency key, as for import (same request: the stored reply; other request: 409 `sidecar.key-reused`). Keys are
   shared by every write request kind.
5. `expectedRevision` equal to the revision, else 409 `sidecar.stale`.
6. A stored set has a snapshot with this digest, else 422 `sidecar.set-unknown`. Its `integrity` and `review` are
   both `ok`, else 409 `sidecar.set-damaged`.
7. The bytes are UTF-8 JSON of kind `review-decision`, else 422 `sidecar.role-mismatch` (bytes that are not JSON:
   422 `json.invalid`).
8. The stored decisions of that snapshot followed by this one pass the intake's decision check: each names the
   snapshot (else `pin.snapshot-mismatch`), names an existing target, and links to the decision before it, the
   first to none (else `editor.chain-broken`). A failure is 422 with the intake's code.

On success the decision is appended, the revision increases by one, and the reply is
`{"revision": r, "snapshotDigest": d, "document": pin}`.

## 3. Assessments

`PUT /api/interpretations-assessment`, the same request shape with one endpoint assessment as `document`. Checks 1 to
6 as for decisions; then the kind must be `endpoint-assessment` (else 422 `sidecar.role-mismatch`); then the intake's
assessment check against the snapshot, its profile and the stored decisions of that snapshot (the declared closure
must be the computed one, else `editor.closure-mismatch`; every decision it refers to must be stored, else
`pin.decision-unknown`). An assessment with the same digest as a stored one about the same snapshot gives
`{"stored": false, "revision": r, "snapshotDigest": d, "document": pin}` without a new revision; otherwise it is
appended, the revision increases by one, and the reply is `{"stored": true, ...}` with the new revision. A later
assessment of the same endpoint does not replace an earlier one; both stay listed and the later one is `current`.

## 4. Review integrity

`review` of a set is computed again on every read: `ok` when every stored decision and assessment of its snapshot
still has its recorded bytes and the decisions still pass the decision check in storing order and every assessment
still passes the assessment check against the decisions stored before it; otherwise `damaged`. Nothing is dropped.

## 5. Backup and restore

Backups live in the folder `<dir>/<stem>.interpretations.backups/`. `backups` in a `ready` reply lists the file names
there, sorted.

`PUT /api/interpretations-backup` with `{"sidecarId": s, "expectedRevision": n}`: checks state, shape, sidecar id and
revision as above (no idempotency key). It writes a complete copy of the sidecar named `r<revision>-<12 hex>.sqlite3`
and replies `{"backup": name, "revision": r}`. The revision does not change.

`PUT /api/interpretations-restore` with `{"sidecarId": s, "expectedRevision": n, "backup": name}`:

1. State `ready`, else 409 `sidecar.<state>`.
2. Shape: exactly these keys; `backup` a file name matching `^(v1-)?r[0-9]+-[0-9a-f]{12}\.sqlite3$`. Else 422
   `sidecar.request`.
3. `sidecarId` equal, else 409 `sidecar.id-mismatch`.
4. `expectedRevision` equal, else 409 `sidecar.stale`.
5. The backup file exists in the backup folder, else 422 `sidecar.backup-unknown`.
6. The backup is a sidecar of schema version 2, bound to this workspace database, with the same `sidecarId`, and
   every set in it has `integrity` and `review` `ok`. Else 422 `sidecar.backup-invalid`.

Then the current sidecar is first saved as a backup (as by the backup request), and the sidecar's content becomes the
backup's content, with its revision set to the current revision plus one (so a window that read the sidecar before the
restore is refused as stale). The reply is `{"revision": r, "backup": name, "saved": <name of the saved backup>}`.
The backup used is not changed. A refused restore changes nothing.

## 6. Migration

`PUT /api/interpretations-migrate` with `{}`:

- `older` (schema version 1): a complete copy of the sidecar is saved as `v1-r<revision>-<12 hex>.sqlite3` in the
  backup folder, then the sidecar becomes schema version 2 with the same sets and the revision plus one. The reply is
  the `ready` state.
- `ready`: nothing changes; the reply is the `ready` state.
- other states: 409 `sidecar.<state>`, nothing changes.

A `v1-` backup cannot be restored into a schema version 2 sidecar (step 6 of restore).

## 7. Still not here

Screens, the review report and returned documents (B2, B3), revision transfers (B4).
