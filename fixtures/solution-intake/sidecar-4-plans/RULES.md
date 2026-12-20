# Interpretation sidecar, schema version 4: conversion plans (P4-F stage C, C4b-2)

Conversion plans (editor 2.16.0, `../conversion-plan-2.16.0/RULES.md`) are computed by Tyr from what the sidecar stores and kept in it beside the documents they are about. Every rule of `../sidecar-4/RULES.md` (and, through it, of `../sidecar-1`, `../sidecar-2` and `../transfer-1`) applies unless said otherwise. The schema version stays 4: a plan is a row of the editor documents table. These rules are written before the implementation and are the only input of the expected results in `oracle.json`.

## 1. What a plan is about

A plan's subject is one stored generation contract (any version the sidecar stores). Its run is one stored virtual run, or none. Object templates are not stored in the sidecar, so a plan about one is not made here. A plan is never sent by the client: `PUT /api/interpretations-editor` with a conversion plan document is still 422 `sidecar.role-mismatch`.

The inputs of a plan are what the subject's own check reads (`../sidecar-4/RULES.md` section 2 step 10): the subject's stored snapshot set (snapshot, bundle, profile), the snapshot's stored decisions in chain order, the stored semantic context the subject names and that context's stored chain, and every stored wire document. The plan's workspace SHA-256 (conversion plan RULES section 4) is computed over these documents, the subject and the run; the context chain is not part of it (it is fixed by the context's digest).

## 2. Making a plan

`PUT /api/interpretations-plan` with `{"sidecarId": s, "expectedRevision": n, "idempotencyKey": k, "planId": p, "subject": pin, "run": pin or null}`. A pin here is `{"kind", "contractVersion", "id", "version", "digest"}`, exactly those keys, each a string.

Checks, in this order; the first failing check decides the reply:

1. State `ready`, else 409 `sidecar.<state>`.
2. Request shape: exactly these keys; `planId` a string matching `^[a-z][a-z0-9._/-]*$` of at most 200 characters; `subject` a pin; `run` a pin or `null`; the other keys as for import. Else 422 `sidecar.request`.
3. `sidecarId` equal, else 409 `sidecar.id-mismatch`.
4. Idempotency key, as for import (shared by every write kind).
5. `expectedRevision` equal to the revision, else 409 `sidecar.stale`.
6. `subject.kind` is `generation-contract` and `run` (when given) has kind `virtual-run`, else 422 `sidecar.role-mismatch`.
7. The subject is a stored generation contract with that id, version and digest (contract version included), else 422 `sidecar.contract-unknown`. The run, when given, is a stored virtual run with that id, version, digest and contract version, else 422 `sidecar.run-unknown`. A stored document whose bytes are damaged is 409 `sidecar.input-damaged`.
8. The inputs of section 1: the subject's set must have `integrity` and `review` `ok` (else 409 `sidecar.set-damaged`); any damaged input (context, chain, wire document) is 409 `sidecar.input-damaged`.
9. The plan is computed by the conversion plan rules with id `p` and version `1.0.0`. A refusal there (the subject's own check, `plan.run-mismatch`, and the like) is 422 with that code.
10. A stored conversion plan with id `p` and version `1.0.0`: with the same digest, the reply is `{"stored": false, ...}` as below and nothing changes (the request is still recorded under its key); with another digest, 409 `sidecar.document-conflict`.

On success the plan is stored as an editor document (kind `conversion-plan`, contract version `2.16.0`, its snapshot digest the subject's), the revision increases by one, and the reply is `{"stored": true, "revision": r, "document": pin, "status": "candidate" | "blocked", "blockers": [...]}`; a duplicate gives the same keys with `"stored": false` and the current revision.

## 3. Reading

A plan is listed in `editor` like every other editor document (`../sidecar-4/RULES.md` section 3). Its `check` is computed again on every read: the conversion plan check (RULES section 5 there) against its stored subject and run and the inputs of section 1 as stored now. It is `ok`, or the code that check gives (`plan.stale` when the subject's result or, for a candidate, the workspace changed; the subject's own code when the subject's check now refuses), or `sidecar.input-damaged` when the plan, its subject, its run or an input is damaged or the set is no longer `ok`. A stale plan is kept and listed, never dropped or changed; a new plan with another id may be made. Damage reaches a document's `check` only through what that document's own check reads (`../sidecar-4/RULES.md` section 2 step 10): a damaged snapshot set makes the `check` of a contract about it and of a plan about that contract `sidecar.input-damaged`, but not the `check` of a virtual run, which reads only its contract and the wire documents; a document whose own bytes are damaged has `check` `sidecar.input-damaged`.

So a candidate goes stale when any input changes: a new decision on its snapshot or a new wire document (every stored wire document is an input). Its context and that context's chain cannot change (they are pinned by digest). A blocked plan pins no workspace and goes stale only when its subject's result changes.

## 4. Interrupted writes

Every write is one SQLite transaction that records the reply under its idempotency key in the same transaction. A process interrupted before the commit leaves the sidecar as it was (same revision, no row); a retry with the same key and request then stores the plan. A process interrupted after the commit, before the reply reaches the client, has stored the plan; a retry with the same key and request returns the recorded reply unchanged (same revision, `"stored": true`), and a retry with a new key is a duplicate (`"stored": false`).

## 5. Backups and restores

Plans are editor documents: a backup holds them, a restore takes only a backup whose every editor document (plans included) has `integrity` `ok`, and a restore brings back exactly the plans of the backup.

## 6. Not here

Adoption of a plan, its receipt, receipt recovery and duplicate adoption (stage D); plans about object templates; screens (C5). A plan is never an approval.
