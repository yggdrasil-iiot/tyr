# The 2.29.0 manifest builder: one stored candidate, read from the sidecar (P4-F stage D, D1b)

Status: rules for the implementer and the independent oracle writer. Code: `backend/interpretation_evidence.py`. Cases: `cases.json`. Expected results: `oracle.json`, written separately. The manifest itself, its documents, pins and bundle paths: `fixtures/solution-intake/interpretation-evidence-2.29.0/RULES.md` (below "2.29.0 RULES"), sections 3 to 5. The sidecar: `fixtures/solution-intake/sidecar-4/RULES.md` and `sidecar-4-plans/RULES.md`.

## 0. What this is and is not

- The builder turns one conversion plan stored in the interpretation sidecar into the interpretation part of a 2.29.0 proposal: the carried interpretation files (`data/interp/<evidence id>.json`), their evidence artifacts (`evidence/<evidence id>.json`) and the manifest (`interpretation/0.json`), with their proposal entries.
- **Read-only.** It opens the sidecar on a read-only connection, reads everything in one read transaction and writes nothing: the sidecar file, its revision and the workspace database stay as they were.
- **It does not adopt, export or submit.** The wire documents, their own evidence and the proposal envelope come from the caller (D3a adopts, D3b submits). Until then nothing calls the builder outside tests and the D1a generator.
- **Tyr-side checks only.** The builder refuses what Bifrost would refuse for its capability (subject, profile), a plan that is not a candidate or no longer holds, and wire documents that do not match what the plan pinned. Judging the content (closure, decisions, correspondence) stays with Bifrost.

## 1. Inputs

- `db`: the workspace database path; the sidecar is the file beside it (sidecar-1 RULES).
- `plan`: a pin `{kind, contractVersion, id, version, digest}` of a stored conversion plan.
- `adoption`: the manifest's `adoption` record (2.29.0 RULES section 2): exactly the members `workspaceRevision` (an integer of at least 1), `workspaceSha256` (64 lower-case hex digits) and `idempotencyKey` (`^[a-z][a-z0-9._-]{0,99}$`).
- `wire`: the wire documents the proposal will carry, `(kind, id, version) -> bytes`.
- `at`: the `capturedAt` of every evidence artifact the builder writes.

## 2. Reading the sidecar

Checked in this order; the first failure refuses with the code shown and nothing else is checked.

1. The sidecar is `ready` (sidecar-1 RULES); otherwise `sidecar.<state>` (`sidecar.absent`, `sidecar.damaged`, ...).
2. `plan` is a pin (exactly the five members, each a string) of kind `conversion-plan`; otherwise `evidence.request`.
3. `adoption` has the shape of section 1; otherwise `evidence.request`.
4. A conversion plan is stored under `(kind, id, version)` of the pin with the pin's `digest`, and its own five pin members equal the pin; otherwise `evidence.plan-unknown`. A stored plan whose bytes are damaged gives `evidence.plan-stale`.
5. The stored plan passes the sidecar's plan check against what is stored now (sidecar-4-plans RULES section 3), and every document it reads is intact; otherwise `evidence.plan-stale`.

The carried documents are then the stored bytes, as stored: the snapshot set of the subject's `snapshotRef.digest` (snapshot, bundle, profile), the semantic context the subject pins, the set's review decisions in chain order, the subject (generation contract), the plan's run, and the plan. `plan_wire` is every stored wire document `(kind, id, version) -> SHA-256` (what the plan was computed with, since step 5 passed). A conversion plan is stored as the RFC 8785 form of the document (sidecar-4-plans RULES), so its carried bytes are that form.

## 3. Assembling

Checked in this order, on the carried documents; the first failure refuses with the code shown.

1. `adoption` has the shape of section 1; otherwise `evidence.request`.
2. **Subject**: the plan's `body.subject.contractVersion` is `2.3.0` with `body.target.shape` `mapping`, or `2.11.0` with `body.target.shape` `source` (a plan whose `target` is `null` has no shape); otherwise `evidence.subject-unsupported`.
3. **Candidate**: the plan's `body.status` is `candidate`; otherwise `evidence.not-candidate`.
4. **Profile**: the snapshot's top-level `contractVersion` is `1.1.0`, and the profile's `body.supports` is a non-empty list in which every entry's `inputFormats` is exactly `["synthetic"]`; otherwise `evidence.profile-unsupported`.
5. **Basis**: the SHA-256 of the RFC 8785 form of the sorted rows `[kind, id, version, digest]` of the contract, the run, the snapshot, the bundle, the profile, the context and every decision, plus `[kind, id, version, sha256]` of every `plan_wire` entry, equals the plan's `body.basis.workspace` (2.16.0 RULES section 4); otherwise `evidence.plan-stale`.
6. **Targets**: every wire pin in the plan's `body.target` (a member whose value is an object with `kind` and `sha256`, or a list of such objects: sources, graphs, semantic definition, target instance, mapping set), in target member order, is a key of `wire` whose bytes have the pinned SHA-256; otherwise `evidence.target`.
7. **Plan inputs**: every `plan_wire` entry, in `(kind, id, version)` order, that is also a key of `wire` has the same SHA-256 as those bytes; otherwise `evidence.plan-inputs`. A wire document the plan did not read, or a plan input the proposal does not carry, is allowed.

Then the files are written as 2.29.0 RULES sections 3 to 5 say, with these values:

- Evidence ids, media types, document pins and the order of the carried documents: 2.29.0 RULES section 3. Each pin's `sha256` is the SHA-256 of the carried bytes.
- Each evidence artifact: `origin` `synthetic`, `capturedAt` `at`, `product` `null`, `scope` the sorted set of `equipmentInstanceId` values of the `wire` documents that have one.
- The manifest: `id` `interp-<adoption.idempotencyKey>`; `planInputs` the rows of step 5, sorted, as objects; `adoption` the given record; every other member as 2.29.0 RULES section 3 and 4 give it.
- Each JSON file the builder writes (artifacts, manifest) is written as Tyr writes documents (2.29.0 RULES section 7); carried files keep their stored bytes.
- Proposal entries: one per evidence artifact, in carried order, then the manifest's.

The D1a generator builds its interpretation files with the same assembly (`assemble`), so the D1a valid bundles are what the builder writes for those documents.

## 4. Not carried

- The earlier semantic contexts a context's `previousContextRef` names: the context's digest fixes them and the plan's workspace does not include them (2.16.0 RULES section 4); they are not part of the manifest.
- Endpoint assessments, transfer records and documents of other snapshots.

## 5. Cases

`cases.json` gives, per case, a scenario (`g23-temp` or `g211-recipe-a`, the D1a valid bundles under `fixtures/solution-intake/interpretation-evidence-2.29.0/valid/`) and one of:

- a **sidecar case**: the standard setup, optional `extra` steps, then one build request, optionally changed;
- an **assemble case**: `assemble` called directly with the scenario's documents, one carried document changed.

The standard setup on a fresh workspace database: start the sidecar; import the scenario's snapshot, bundle and profile (`data/interp/interp-snapshot.json`, `-bundle`, `-profile`); store each `data/interp/interp-decision-<n>.json` in order; store the context with every `wire/` document of the bundle; store the contract; store the run; store the plan with `planId` `synthetic/d1a/plan-<scenario>`, the contract and the run. The standard request: the stored plan's pin, the manifest's `adoption` of the D1a bundle, `wire` every `wire/` document of the bundle, `at` `2026-12-19T00:00:00Z`.

Changes and extra steps:

- `skip-start`: no setup at all.
- `plan` / `adoption`: a member of the request set (`set`) or removed (`remove`).
- `changes` (in place of `change`): several such `plan` / `adoption` changes, applied in order.
- `plan-blocked`: an extra plan, `planId` `synthetic/d1b/blocked`, the same contract and no run; the request names it.
- `contract`: an extra semantic context (`fixtures/solution-intake/<context>`, stored as it is) and an extra contract, `fixtures/solution-intake/<file>` with every assembly wire pin's `sha256` set to the SHA-256 of the scenario's wire document of that key and the digest stamped again, stored, then a plan `synthetic/d1b/other` with no run; the request names it.
- `tamper`: one stored blob changed after the setup (`wire` the n-th wire document in `(kind, id, version)` order, `plan` the plan document).
- `wire-drop` / `wire-append`: the request's `wire` without that document, or with a newline appended to its bytes.
- `assemble`: the carried document of that role parsed, one member set (`pointer`, `value`), written again as Tyr writes documents (its digest not stamped again).

The result of a case is `ok` or the refusal code. For an `ok` case the result also says whether the manifest equals the D1a bundle's manifest (`manifestEqualsD1a`), and if not, the JSON pointers that differ (`manifestDiffers`).
