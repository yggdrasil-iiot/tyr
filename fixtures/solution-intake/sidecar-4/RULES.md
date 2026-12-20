# Interpretation sidecar, schema version 4: editor documents (P4-F stage C, C4b-1)

Schema version 4 stores the editor documents of stages A to C beside the snapshot sets they are about: semantic contexts, generation contracts and virtual runs, with the wire documents their checks read. Conversion plans follow in C4b-2. Every rule of `../sidecar-1/RULES.md`, `../sidecar-2/RULES.md` and `../transfer-1/RULES.md` (location, binding, states, writes, compare-and-set, idempotency, immutability, damage, backup, restore) applies unless said otherwise. These rules are written before the implementation and are the only input of the expected results in `oracle.json`.

## 1. Schema version 4

- A new sidecar is created with schema version 4. Status reports `schemaVersion` 4. `newer` means greater than 4, `older` less than 4.
- Two immutable tables are added. **Wire documents**: the bytes of each wire document a stored editor document's check reads, keyed by `(kind, id, version)`, with their SHA-256. **Editor documents**: the bytes of each stored semantic context, generation contract and virtual run, with its kind, contract version, id, version, digest, the snapshot digest it is about (`null` for a semantic context, which is bound to no snapshot) and the sidecar revision that stored it. Rows are never updated or deleted, except by a restore.
- Nothing is added to the workspace database; the workspace Store still never calls the sidecar.

## 2. Storing an editor document

`PUT /api/interpretations-editor` with `{"sidecarId": s, "expectedRevision": n, "idempotencyKey": k, "document": b, "wire": [w, ...]}`: `b` the base64 of one editor document's bytes, each `w` the base64 of one wire document's bytes (0 to 32 of them).

Checks, in this order; the first failing check decides the reply:

1. State `ready`, else 409 `sidecar.<state>`.
2. Request shape: exactly these keys; `document` and each `wire` entry valid base64 of 1 to 524288 bytes; `wire` a list of at most 32; the other keys as for import. Else 422 `sidecar.request`.
3. `sidecarId` equal, else 409 `sidecar.id-mismatch`.
4. Idempotency key, as for import (shared by every write kind).
5. `expectedRevision` equal to the revision, else 409 `sidecar.stale`.
6. Each `wire` entry is UTF-8 JSON with string `kind`, `id` and `version` (else 422 `sidecar.wire-invalid`; bytes that are not JSON: 422 `json.invalid`). Two entries with the same `(kind, id, version)` and different bytes, or an entry whose key is stored with other bytes: 409 `sidecar.wire-conflict`.
7. The document is UTF-8 JSON (else 422 `json.invalid`) of a kind and contract version this sidecar stores: `semantic-context` 2.3.0; `generation-contract` 2.3.0, 2.4.0, 2.5.0, 2.6.0, 2.7.0, 2.11.0 or 2.12.0; `virtual-run` 2.10.0 or 2.13.0. Else 422 `sidecar.role-mismatch`.
8. A stored editor document with the same kind, id and version: with the same digest, the reply is `{"stored": false, "revision": r, "document": pin}` and nothing changes (the request is still recorded under its key); with another digest, 409 `sidecar.document-conflict`.
9. Its references, against what is stored (the wire documents of this request count as stored for this step and the next):
   - a semantic context: the chain its `previousContextRef` names, each earlier context stored (else 422 `sidecar.context-unknown`);
   - a generation contract: its `snapshotRef` digest names a stored set (else 422 `sidecar.set-unknown`), whose `integrity` and `review` are `ok` (else 409 `sidecar.set-damaged`); its `semanticContextRef` names a stored context (else 422 `sidecar.context-unknown`);
   - a virtual run: its `contract` pin names a stored generation contract (else 422 `sidecar.contract-unknown`).
10. The document's own check, as merged, with these inputs; a refusal is 422 with the check's code:
   - a semantic context: `check_semantic_context_23` with every stored wire document and the stored chain, newest first;
   - a generation contract: its version's check with the set's snapshot, bundle and profile, the snapshot's stored decisions in chain order, the stored context and its chain, and every stored wire document;
   - a virtual run: its version's check with the stored contract and every stored wire document.

On success the new wire documents and the document are stored, the revision increases by one, and the reply is `{"stored": true, "revision": r, "document": pin, "wire": [pins of the wire documents stored by this request, sorted by kind, id, version]}`. A wire pin is `{"kind", "id", "version", "sha256"}`; a document pin is `{"kind", "contractVersion", "id", "version", "digest"}`.

## 3. Reading

A `ready` reply also has `editor`: the stored editor documents in storing order, each `{"document": pin, "snapshotDigest": d or null, "sidecarRevision": r, "integrity": "ok" | "damaged", "check": "ok" | <code>}`, and `wire`: the stored wire documents sorted by kind, id, version, each a wire pin with `"integrity"`.

`integrity` is computed again on every read: `ok` when the stored bytes still have their recorded SHA-256 (and, for an editor document, still parse to a document of the recorded kind, id, version and digest). `check` is computed again on every read by section 2 step 10 with what is stored now; a document whose inputs are damaged or missing, or whose check now refuses, gives that code (`sidecar.input-damaged` when an input it reads is damaged). Every stored wire document is an input of every check that takes wire documents (step 10 gives each check all of them), so one damaged wire document makes the `check` of every stored context, contract and run `sidecar.input-damaged`, whether or not the checker would have looked that document up. Nothing is dropped. A later decision about a snapshot can change a stored contract's `check`; the stored bytes never change.

## 4. Migration and backups

`PUT /api/interpretations-migrate` takes a version 1, 2 or 3 sidecar to version 4: it first saves a backup named `v<old>-r<revision>-<12 hex>.sqlite3`, then adds every missing table and immutability trigger, and the revision increases by one. Sets, decisions, assessments, transfers, requests and restores are kept as they were; a migrated sidecar has no editor or wire documents.

Backup names follow one rule for every schema version: `^(v[1-9][0-9]*-)?r[0-9]+-[0-9a-f]{12}\.sqlite3$`. A restore takes only a backup with the current schema version (4), bound to this workspace, with the same sidecar id, whose every set has `integrity` and `review` `ok`, every transfer `integrity` `ok`, and every editor and wire document `integrity` `ok`; else 422 `sidecar.backup-invalid`. A well-named older backup (for example `v3-...`) is therefore `sidecar.backup-invalid`, not `sidecar.request`.

## 5. What stays as it was (MG07)

- An editor that never starts the feature never creates or opens the sidecar; an absent sidecar is `absent` and every write is 409 `sidecar.absent`.
- The workspace database is never written by any request here.
- Earlier contract versions are stored and checked as merged; nothing re-judges them (the value-flow rule for earlier contracts belongs to the conversion plan, C4b-2).

## 6. Not here

Conversion plans, their re-check and stale refusal, interrupted plan writes (C4b-2); adoption and receipts (stage D); screens (C5).
