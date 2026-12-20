# Submission of one adopted 2.16.0 candidate as wire 2.29.0 (P4-F stage D, D3b)

Status: rules for the implementer and the independent oracle writer. Code: `carry` in `backend/interpretation_adoption_216.py`, called from `interpretation_adoption.carry` and `publication.build`. Cases: `cases.json`. Expected results: `oracle.json`, written separately. The adoption is `../adoption-216-api/RULES.md` (below "D3a-2 RULES"); the record and the workspace are `../adoption-216/RULES.md` ("D3a-1 RULES"); the manifest is the D1b builder's (`../interpretation-evidence-builder/RULES.md`, "builder RULES") and the wire 2.29.0 rules (`../interpretation-evidence-2.29.0/RULES.md`, "2.29.0 RULES"); the D1a bundles are `../interpretation-evidence-2.29.0/valid/`.

## 0. What this is and is not

- An export (`PUT /api/submissions`, `publication.export`) whose selection holds the documents of one 2.0.0 adoption record (D3a-2) builds a proposal of wire version 2.29.0: the selected workspace documents as before, plus the carried interpretation files, their evidence artifacts and the interpretation-evidence manifest (2.29.0 RULES section 5).
- The manifest is assembled by the D1b builder from what the adoption stored, never from the sidecar: the evidence bytes stored with the record, the record's adoption values and the adopted documents' bytes. A sidecar changed or removed after the adoption does not change the submission.
- Bifrost judges the submission with its own code (stages D2a and D2b). Tyr's part ends with its package check (2.29.0 RULES section 6). A Bifrost acceptance is not product support and not an approval of anything outside the synthetic scenarios.
- D0 adoptions (record 1.0.0) keep the 2.28.0 submission unchanged. One proposal carries the documents of one adoption.
- There is no screen (D4b).

## 1. Which records

A selection holds an adoption when it holds a document (by kind and id) that the record's `generated` lists (D0 rule, unchanged). When any held record is a 2.0.0 record, the selection must hold exactly one record; otherwise the export is refused (`export.one-adoption`).

## 2. The checks, in order

The first failure refuses the export; nothing is written (no submission row, no folder).

1. **Evidence present.** The export reads the stored adoption rows in its own transaction. When the build is given no stored rows at all: `export.no-evidence`. When the record's key has no stored row, or the stored row's record is not the workspace record: `export.evidence-missing`.
2. **Evidence intact.** A stored evidence row whose bytes do not match the SHA-256 stored with them: `export.evidence-damaged`.
3. **Evidence complete.** The stored roles are not exactly the roles of the record's `evidence`, or a role's bytes do not hash to the record's SHA-256 for it: `export.evidence-missing`.
4. **Together.** Every document of the record's `generated` is in the selection with its version: otherwise `export.not-together`. Its bytes in the package hash to the record's `sha256` for it: otherwise `export.document-changed`.
5. **Manifest.** The builder (builder RULES section 3) assembles the manifest from:
   - the carried bytes: the stored roles `snapshot`, `bundle`, `profile`, `context`, `decision-1` ... `decision-<n>` (in that order), `contract`, `run` and `plan`;
   - the plan's wire rows: the stored `plan-wire` list read back as `(kind, id, version) -> sha256`;
   - the wire bytes: the package bytes of the record's `generated` documents (no other document);
   - the adoption: `{workspaceRevision: <the revision the adoption committed>, workspaceSha256: <Tyr's digest of the workspace that adoption committed>, idempotencyKey: <the key>}`;
   - `capturedAt` of the evidence artifacts: the record's `adoptedAt`.

   A builder refusal (`evidence.*`) refuses the export (`export.manifest`). The adoption ran the same assembly with the same values before it committed (D3a-2 RULES section 3 step 12), so this refusal means the stored bytes changed in a way their SHA-256 does not show.

The proposal's `schemaVersion` is the manifest's (`2.29.0`); the builder's files and entries are added to the package after the selected documents, and a path already in the package refuses the export.

## 3. What the submission carries

- The wire documents: the selected workspace documents, at the paths the package builder gives them, with the bytes Tyr writes; the adopted ones are the bytes they were adopted with (D3a-2 RULES section 3 step 8), so each adopted document's SHA-256 is that of its D1a file.
- The evidence artifacts the adopted documents cite: the notes Tyr writes from the record (D3a-1 RULES section 4), not the D1a notes.
- The carried interpretation files at `data/interp/<evidence id>.json`, with these bytes: the D1a file bytes for every role except the conversion plan; the conversion plan is the bytes the sidecar stored for it, which is the UTF-8 JCS form (RFC 8785) of the plan document (the parsed document is the D1a plan). Their evidence artifacts (`evidence/<evidence id>.json`) have `capturedAt` = the record's `adoptedAt`.
- The manifest at `interpretation/0.json`, with `id` `interp-<key>` and `adoption` as in section 2 step 5.

## 4. Cases

Each case starts as a D3a-2 case with change `none` (D3a-2 RULES section 5: a workspace at revision 2 and its sidecar, then one adoption, committed at revision 3) with the scenario and the idempotency key `d3a-<scenario>`, unless the change names another key. Then the change, then one export of the adopted mapping set (`mappingSetIds` = the id of the record's `mapping-set` document, `includeWrites` false, stream `line1`, no Bifrost adapter):

- `export`: nothing else.
- `key`: the adoption uses the idempotency key `value` instead.
- `evidence-missing`: the stored evidence row of role `role` is deleted.
- `evidence-damaged`: the stored bytes of role `role` are replaced by `{}` and a line feed, keeping the stored SHA-256.
- `relabel-target`: the workspace's target instance gets the label `value` in one workspace save (revision 4), and the export names revision 4.

## 5. Output

A refused export: `{"result": <code>, "submissions": 0}`.

An export that succeeds:

```
{"result": "ok", "submissions": 1, "schemaVersion": <proposal schemaVersion>, "preflight": <the package check's findings>,
 "wire": [[kind, id, version, sha256 of the package bytes] for every proposal entry of kind source-definition, value-graph,
          semantic-definition, target-instance or mapping-set, sorted],
 "carried": {<evidence id>: sha256 of data/interp/<evidence id>.json},
 "artifacts": [ids of every proposal entry of kind evidence-artifact, sorted],
 "manifest": {"id": <manifest id>, "adoption": {"workspaceRevision": ..., "idempotencyKey": ...},
              "sameAsD1a": [the manifest members whose value equals the same member of the scenario's D1a manifest, sorted]}}
```

`sameAsD1a` looks at the members `kind`, `schemaVersion`, `mimir`, `inputManifest`, `endpoint`, `closure`, `captureScope`, `exclusions`, `scope`, `editor`, `planInputs`, `planBasis`, `status`, `equivalence`, `unconfirmed`, `targets`, `id` and `adoption`.
