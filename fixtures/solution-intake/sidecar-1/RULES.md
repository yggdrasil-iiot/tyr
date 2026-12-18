# Interpretation sidecar, schema version 1 (P4-F B1a)

These rules define what an observer of the Tyr editor HTTP API sees when it starts the interpretation sidecar and
imports snapshot sets into it. They are written before the implementation and are the only input of the expected
results in `oracle.json`. Table names, SQL and file layout inside the sidecar are not part of the rules.

## 1. Location and binding

- The workspace database is one SQLite file `<dir>/<stem><suffix>` (for example `editor.sqlite3`). Its sidecar is
  `<dir>/<stem>.interpretations.sqlite3`.
- When the sidecar is created it records a binding: a fingerprint of the absolute path of the workspace database it
  was created beside. A sidecar whose binding does not match the workspace database it is found beside is
  `foreign` (a copied or moved pair, or another database with the same stem).
- The sidecar records, as provenance only, the workspace revision and workspace SHA-256 at creation and at each
  import. They are never a validity condition.

## 2. States

`GET /api/interpretations` reports the state. It never creates, opens for writing or changes any file.

| state | condition, checked in this order |
|---|---|
| `absent` | no file at the sidecar path |
| `damaged` | the file is not a SQLite database, fails the SQLite integrity check, is not marked as a Tyr interpretation sidecar, or has no readable metadata |
| `newer` | the recorded schema version is greater than 1 |
| `older` | the recorded schema version is less than 1 |
| `foreign` | the binding does not match (section 1) |
| `ready` | otherwise |

The reply is `{"state": ...}`; when the state is `ready` it also has `sidecarId`, `schemaVersion` (1), `revision`
and `sets` (section 5). A `newer`, `older` or `foreign` reply also has `schemaVersion`.

## 3. Start

`PUT /api/interpretations-start` with the body `{}`.

- `absent`: the sidecar is created with revision 0, no sets and a new random `sidecarId`, and the reply is the
  `ready` state. Creation is all or nothing: a failed start leaves no file.
- `ready`: nothing changes; the reply is the current `ready` state (a repeated start is harmless).
- `damaged`, `newer`, `older`, `foreign`: refused with HTTP 409 and the code `sidecar.<state>`; the file is not
  changed.

## 4. Import

`PUT /api/interpretations-import` with
`{"sidecarId": s, "expectedRevision": n, "idempotencyKey": k, "files": {"snapshot": b, "bundle": b, "profile": b}}`,
each `b` the base64 of the bytes of one Mimir document as received.

Checks, in this order; the first failing check decides the reply:

1. The sidecar state is `ready`, else 409 `sidecar.<state>` (for `absent` no file is created).
2. The request has exactly these keys; `sidecarId` is a string; `expectedRevision` is a nonnegative integer;
   `idempotencyKey` matches `^[a-z][a-z0-9._-]{0,99}$`; `files` has exactly the three roles; each value is valid
   base64 of 1 to 524288 bytes. Else 422 `sidecar.request`.
3. `sidecarId` equals the sidecar's, else 409 `sidecar.id-mismatch`.
4. If the key was used by an earlier successful import: with the same request (same sidecarId, expectedRevision and
   the same bytes per role) the reply is that import's stored reply and nothing changes; with any other request,
   409 `sidecar.key-reused`.
5. `expectedRevision` equals the current revision, else 409 `sidecar.stale`.
6. Each file is UTF-8 JSON read by the interpretation intake rules, and the role holds the expected kind
   (`interpretation-snapshot`, `source-bundle`, `interpretation-profile`), else 422 `sidecar.role-mismatch`. The
   three documents pass the intake's pinned check (the snapshot pins this bundle and this profile, digests match,
   one contract version). A failure is 422 with the intake's code. The codes used by the cases are
   `json.invalid` (not JSON), `json.duplicate-key`, `digest.mismatch` (a document's bytes changed after its digest
   was computed), `pin.profile-mismatch` (the snapshot pins another profile) and `pin.bundle-mismatch`.
7. If a set with the same snapshot (same kind, id, version and digest) is already stored: the reply is
   `{"imported": false, "revision": r, "set": <the stored set>}`, the revision does not change, and the key is
   recorded so that step 4 applies to it.
8. Otherwise the set is stored and the revision increases by one. The reply is
   `{"imported": true, "revision": r, "set": <the new set>}`.

A refused import (any 409 or 422) changes nothing: no revision, no set, no key.

Documents are identified by kind, id, version and digest. Two documents with the same kind, id and version but a
different digest are two documents; neither replaces the other. A document already stored (same four values) is
shared by the sets that pin it.

## 5. Sets

A set in a reply or in `sets` is

```
{"snapshot": pin, "bundle": pin, "profile": pin, "sidecarRevision": r, "workspaceRevision": w,
 "workspaceSha256": h, "integrity": "ok" | "damaged"}
```

where a pin is `{"kind", "id", "version", "digest"}` copied from the document, `sidecarRevision` is the revision the
import produced, and `workspaceRevision` / `workspaceSha256` are the workspace's at that import. `sets` is in import
order.

`integrity` is computed again on every read from the stored bytes: `ok` when every stored byte sequence still has
its recorded SHA-256 and the three documents still pass the checks of section 4 step 6 with the same pins;
otherwise `damaged`. A damaged set stays listed; it is never dropped or repaired silently.

## 6. Isolation

- No sidecar request changes the workspace database (its revision, body, scenarios, submissions or tables).
- Opening the editor on a workspace database, and every request that is not a sidecar request, never creates or
  reads the sidecar file.
- Stored sets, documents and bytes are never updated or deleted by the editor.

## 7. Not in schema version 1

Review decisions, assessments, plans, transfers, backup and restore, and migration arrive with schema version 2
(B1b). Adoption and submission are not reachable from the sidecar.
