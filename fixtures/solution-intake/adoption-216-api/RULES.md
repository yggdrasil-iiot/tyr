# Adoption of one stored 2.16.0 candidate (P4-F stage D, D3a-2)

Status: rules for the implementer and the independent oracle writer. Code: `adopt` in `backend/interpretation_adoption_216.py`, `read` in `backend/interpretation_evidence.py`, the route `/api/interpretations-adopt` in `backend/server.py`. Cases: `cases.json`. Expected results: `oracle.json`, written separately. What the workspace holds after an adoption (the record, the adopted rows, the package and the export refusal) is `../adoption-216/RULES.md` (below "D3a-1 RULES"); the stored candidate and its bytes are those of the D1b builder (`../interpretation-evidence-builder/RULES.md`, below "builder RULES"); the D1a bundles are `../interpretation-evidence-2.29.0/valid/`.

## 0. What this is and is not

- An adoption takes one conversion plan stored in the interpretation sidecar whose status is `candidate` and commits its wire documents to the workspace in one workspace save, with an immutable record and the bytes the plan was computed with. It is explicit: one request, one plan.
- **Submission is D3b.** The adopted documents are exported as `../submission-229/RULES.md` specifies (D3a-1 RULES section 5).
- **Tyr invents no equipment and no connection.** The workspace must already hold the equipment rows and logical connections the adopted documents name.
- Not supported: adopting into a workspace that already holds one of the documents (by kind and id), for example a second endpoint of a mapping set already in the workspace.
- There is no screen (D4b).

## 1. The request

`PUT /api/interpretations-adopt` (header `X-Tyr-Editor: 1`) with exactly the members:

- `idempotencyKey`: matches `^[a-z][a-z0-9._-]{0,99}$`;
- `expectedRevision`: an integer of at least 1, the workspace revision the caller saw;
- `workspaceSha256`: 64 lower-case hex digits, Tyr's digest of the workspace the caller saw;
- `plan`: exactly `kind`, `contractVersion`, `id`, `version`, `digest`, each a string, `kind` = `conversion-plan`.

The request's SHA-256 (`requestSha256`) is the SHA-256 of the UTF-8 JCS form of `{"plan": <plan>, "workspaceSha256": <workspaceSha256>}`. The key and the expected revision are not part of it.

## 2. What is adopted

- **The closure.** Start from every wire pin of the plan's `target` (each member, or list member, that has `kind` and `sha256`). Add, again and again, every document a document already in the closure references with a `sourceRef` (a source definition), `graphRef` (a value graph), `semanticDefinitionRef` (a semantic definition) or `targetInstanceRef` (a target instance) object holding string `id` and `version`, at any depth. Each document is looked up by kind, id and version among the wire documents stored in the sidecar; its bytes are the stored bytes.
- **The rows.** Each document of the closure becomes a new row of its workspace section (D3a-1 RULES section 3: `sources`, `graphs`, `semantics`, `targets`, `mappings`), appended in section 2 order of D3a-1 RULES (kind order, then id). A non-source row is the document. A source row is `{"definition": <document>, "label": <id>, "note": <row note>, "origin": "synthetic", "capturedAt": <adoptedAt>}` with the row note `Adopted by Tyr adoption <key> from conversion plan <plan id> <plan version>. This note is not a manual review; the definition keeps the evidence references it was adopted with.` (one line, no line feed).
- **The record** (D3a-1 RULES section 2): `recordVersion` `2.0.0`, `storage` `workspace-commit`, the key, `requestSha256`, `adoptedAt` (the UTC time of the adoption, `YYYY-MM-DDThh:mm:ssZ`), `plan` (the request's plan), `evidence` (role -> SHA-256 of the evidence bytes below), `generated` (one `{kind, id, version, sha256 of the stored bytes}` per closure document, in kind order then id), `citedArtifacts` (the sorted distinct `evidenceRefs[].artifactId` values of the closure documents, at any depth), `before` `{revision: expectedRevision, workspaceSha256}` and `after` `{revision: expectedRevision + 1}`. It is appended to `interpretationAdoptions`.
- **The evidence bytes**, stored in the same transaction as the workspace (in the adoption evidence table D0 created): the builder's carried documents under the roles `snapshot`, `bundle`, `profile`, `context`, `decision-<n>` (chain order, from 1), `contract`, `run` and `plan`, and under `plan-wire` the UTF-8 JCS form of the sorted list of `[kind, id, version, sha256]` of every wire document stored in the sidecar (the rows the plan was computed with).

## 3. The order

The first failure refuses the request with its HTTP status and code; nothing is written.

1. **Shape** (section 1): 422 `adoption.request`.
2. **Key.** A record of `interpretationAdoptions` (of either version) has the key: when it is a 2.0.0 record with the same `requestSha256`, the reply is that adoption's result (section 4) and nothing is written; otherwise 409 `adoption.key-conflict`.
3. **Workspace.** `expectedRevision` is not the current revision, or `workspaceSha256` is not Tyr's digest of the current workspace: 409 `adoption.workspace-changed`. The workspace is not a `2.0.0` workspace (`workspaceVersion`): 422 `adoption.workspace-version`.
4. **Sidecar.** The sidecar is not ready: 409 `sidecar.<state>` (`absent`, `damaged`, `older`, `newer`, `foreign`).
5. **Plan.** The stored plan and its bytes are read as the builder reads them (builder RULES section 2, on one read-only connection): no stored plan with that pin gives 422 `evidence.plan-unknown`; a plan whose check no longer holds gives 422 `evidence.plan-stale`.
6. **Status.** The plan's status is not `candidate`: 422 `adoption.not-candidate`.
7. **Closure** (section 2): a referenced document not stored, or one kind and id in two versions: 422 `adoption.closure`.
8. **Bytes.** A closure document whose stored bytes are not the bytes Tyr writes for that document (JSON, two-space indent, non-ASCII kept, one final line feed): 422 `adoption.wire-bytes`.
9. **Placement**, document by document in kind order then id: one already in some record's `generated` (kind and id): 409 `adoption.already-adopted`; one the workspace already holds (kind and id): 409 `adoption.document-present`.
10. **Cited artifacts.** One starts with `manual-`, `import-` or `interp-` or does not match `^[a-z0-9][a-z0-9._-]{0,99}$`: 422 `adoption.artifact-reserved`; one is named by another 2.0.0 record: 409 `adoption.artifact-shared`.
11. **Workspace check.** The new workspace fails Tyr's workspace check (D3a-1 RULES section 3; for example a missing equipment row or logical connection): 422 `adoption.workspace-invalid`.
12. **Manifest preflight.** The builder assembles the 2.29.0 manifest from the carried bytes, the plan's wire rows and the closure bytes, with the adoption `{workspaceRevision: expectedRevision + 1, workspaceSha256: Tyr's digest of the new workspace, idempotencyKey}` and `adoptedAt`: its refusal (422 `evidence.*`) refuses the adoption.
13. **Save.** One workspace save at `expectedRevision` writes the new workspace, the record and the evidence bytes.

## 4. The result

The reply (and the reply of a replay) is regenerated from the stored record: `{"kind": "interpretation-adoption", "storage": "workspace-commit", "idempotencyKey", "revision": <after revision>, "workspaceSha256": <digest after>, "record", "receiptSha256", "execution": "excluded"}`. The receipt file `<database>.adoptions/<key>.json` is written from the stored record when it is missing or differs, as for D0, so a crash after the save is recovered by sending the same request again. Stored evidence bytes that no longer match their SHA-256 refuse the result with `adoption.evidence-damaged`.

## 5. Cases

`cases.json` gives a scenario (`g23-temp` or `g211-recipe-a`) and one change. The standard setup on a fresh workspace database:

1. The store is created and migrated to workspace 2.0 (revision 1).
2. The pre-adoption workspace is saved at revision 1 (revision 2): `workspaceVersion` `2.0.0`, the D1a workspace's `equipment`, for `g211-recipe-a` the connection row of D3a-1 RULES section 6, and every other section empty.
3. The sidecar is started and filled as the builder cases fill it (builder RULES section 5): the scenario's set, its decisions, its semantic context with every wire document of the bundle, its generation contract and run, and the plan `synthetic/d1a/plan-<scenario>` about them (status `candidate`).
4. The standard request: key `d3a-<scenario>`, `expectedRevision` 2, `workspaceSha256` Tyr's digest of the workspace at revision 2, `plan` the stored plan's pin.

Changes:

- `none`: the standard request.
- `replay`: the standard request, then the same request again.
- `replay-other`: the standard request, then the same key with `workspaceSha256` replaced by the digest after the adoption.
- `second-key`: the standard request, then a request with key `d3a-again` at the new revision and digest.
- `set`: the member of the standard request at `pointer` (a JSON pointer) set to `value`, added when absent.
- `stale-revision`: `expectedRevision` 1.
- `stale-sha`: `workspaceSha256` 64 times `0`.
- `no-sidecar`: the sidecar is never started.
- `blocked-plan`: the request names a second stored plan `synthetic/d1a/plan-<scenario>-no-run`, about the same contract with no run.
- `present`: the pre-adoption workspace also holds the bundle's source definition `id` as a manual row: `{"definition": <the document with its evidenceRefs replaced by the manual reference [{"artifactId": "manual-<id>", "locator": {"kind": "text-line", "line": 1}}]>, "label": <id>, "note": "manual row", "origin": "synthetic", "capturedAt": "2026-12-20T00:00:00Z"}`.
- `drop-equipment`: the pre-adoption workspace has no equipment row (and no connection row).
- `drop-connection`: no connection row is added.
- `crash-after-commit`: the save commits, then the process stops before the result; then the standard request again.
- `receipt-removed`: the standard request, the receipt file deleted, the standard request again.
- `export`: the standard request, then an export of the new revision selecting the bundle's mapping set (no Bifrost configured).

The result of a case is an object with `status` (the HTTP status of the last request, `200` for a result) and `code` (`"ok"` for a result, otherwise the code). For the `export` change the last request is the export: a refused export is `422` with the code of D3a-1 RULES section 5 (`../submission-229/RULES.md`), and an export that succeeds is `{"status": 200, "code": "ok"}` with no other member. For a `200` result the object also has, in this order:

- `revisionAfter`: the result's `revision`;
- `newRevision`: whether the last request wrote a new workspace revision (`false` for a replay);
- `generated`: `[kind, id]` of each entry of the record's `generated`, in record order;
- `citedArtifacts`: the record's `citedArtifacts`;
- `evidence`: the record's `evidence` roles, sorted;
- `packageBytesEqual`: whether every adopted document's proposal entry in the workspace package has the SHA-256 the record's `generated` names;
- `receipt`: whether the receipt file exists and its SHA-256 is the result's `receiptSha256`.
