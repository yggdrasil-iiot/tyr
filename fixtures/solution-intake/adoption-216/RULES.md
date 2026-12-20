# Workspace records of adopted 2.16.0 candidates (P4-F stage D, D3a-1)

Status: rules for the implementer and the independent oracle writer. Code: `backend/interpretation_adoption_216.py`, hooks in `backend/interpretation_adoption.py`, `scripts/import_files.py` and `backend/workspace_v2.py`. Cases: `cases.json`. Expected results: `oracle.json`, written separately. The D1a bundles these cases use: `fixtures/solution-intake/interpretation-evidence-2.29.0/RULES.md` (below "2.29.0 RULES") and its `valid/` folder.

## 0. What this is and is not

- D3a adopts one stored 2.16.0 candidate into the workspace. D3a-1 (these rules) makes the workspace able to hold what an adoption writes: the adoption record and the adopted wire documents with the evidence references the plan pinned. D3a-2 adds the adoption itself (request, checks, evidence bytes, receipt). Nothing here adopts anything: the cases write the record directly through the workspace store, as an adoption save would.
- **Submission is D3b.** A selection that holds a document an adoption record lists is exported as the D3b submission (section 5).
- **Tyr invents no equipment and no connection.** An adopted document whose equipment or logical connection the workspace does not hold is refused, as any other source is.

## 1. Why the workspace needs a rule

The editor requires every source row's definition to cite exactly its own manual note (`evidenceRefs` equal to `[{"artifactId": "manual-<source id>", "locator": {"kind": "text-line", "line": 1}}]`), and writes that note from the row's `note`. A wire document adopted from a candidate cites the evidence it was written with (in the D1a bundles `synthetic-pio-like-manual` and `synthetic-g211-notes`), and changing its bytes would break the SHA-256 the plan pinned. So an adopted row keeps its bytes, and the manual-evidence rule is checked on a projection, as for an imported row (an imported row has `importRef`; an adopted row never has it, so an adoption is never shown as an import).

## 2. The record

An adoption record of a 2.16.0 candidate is one entry of the opt-in workspace section `interpretationAdoptions`, the section the D0 records (recordVersion `1.0.0`) use. Keys and adopted documents are one namespace across both record versions. A record is valid when all of these hold:

- exactly the members `recordVersion` (`"2.0.0"`), `storage` (`"workspace-commit"`), `idempotencyKey`, `requestSha256`, `adoptedAt`, `plan`, `evidence`, `generated`, `citedArtifacts`, `before`, `after`;
- `idempotencyKey` matches `^[a-z][a-z0-9._-]{0,99}$` and no other record of the section (of either version) has it;
- `requestSha256` is 64 lower-case hex digits; `adoptedAt` is a UTC time `YYYY-MM-DDThh:mm:ssZ`;
- `plan` has exactly the members `kind`, `contractVersion`, `id`, `version`, `digest`, each a string, and `kind` is `conversion-plan`;
- `evidence` is a non-empty object whose keys are `snapshot`, `bundle`, `profile`, `context`, `contract`, `run`, `plan`, `plan-wire` or `decision-<n>` (n from 1 to 99) and whose values are 64 lower-case hex digits;
- `generated` is a non-empty list of `{kind, id, version, sha256}` (exactly these members; `kind` one of `source-definition`, `value-graph`, `semantic-definition`, `target-instance`, `mapping-set`; `id` and `version` strings; `sha256` 64 lower-case hex digits), sorted by kind in that order and then by id, and no `(kind, id)` appears twice in the section (in any record of either version);
- `citedArtifacts` is a list of distinct strings in ascending order, each matching `^[a-z0-9][a-z0-9._-]{0,99}$` and none starting with `manual-`, `import-` or `interp-` (ids Tyr writes itself);
- `before` is exactly `{revision, workspaceSha256}` with an integer revision of at least 1 and 64 lower-case hex digits; `after` is exactly `{revision}` with `before.revision + 1`.

A section entry whose `recordVersion` is not `"2.0.0"` is checked as a D0 record (D0's own rules); a 2.0.0 record does not pass them.

## 3. The workspace check

A workspace is checked in this order; the first failure refuses it.

1. **The editor's checks, on the projection.** The projection is the workspace with each source row's definition `evidenceRefs` replaced by its manual reference (section 1) when the row has `importRef` or when some section entry with `recordVersion` `"2.0.0"` lists that source id in `generated` with `kind` `source-definition` (whatever else that entry holds). These checks include: a non-PLC source names an equipment row and no connection, a PLC source names a logical connection of the same equipment and access profile, a connection names an equipment row, and a source row cites exactly its manual reference. Result codes: a source citing anything else gives `workspace.manual-evidence`; a missing connection gives `workspace.connection`; a missing equipment row (for a source, a connection, a target, a graph or a mapping set) gives `workspace.equipment`.
2. **The section.** Every entry is a valid record (section 2); otherwise `record.invalid`.
3. **Cited artifacts.** For each 2.0.0 record, the adopted documents still in the workspace (a row of the section of its kind with that id: `sources` by `definition.id`, `graphs`, `semantics`, `targets`, `mappings` by `id`) cite (any `evidenceRefs[].artifactId` at any depth) only artifacts the record's `citedArtifacts` names; otherwise `record.artifact-unnamed`. No two 2.0.0 records name one artifact; otherwise `record.artifact-shared`. A record may name an artifact no present document cites.
4. **The package.** The workspace's package (section 4) passes Tyr's package check.

A save also keeps the section: a save that is not an adoption save keeps it exactly as it was, and an adoption save appends exactly its own record (`record.append`).

## 4. The package

The workspace package is written as before, then:

- each adopted source row's definition is written as it is (the bytes Tyr writes for a document), replacing the projected one at the same path, and its proposal entry's `sha256` is that file's;
- for each 2.0.0 record and each artifact of its `citedArtifacts` that an adopted document still in the workspace cites: a note `data/notes/<artifact id>.txt` and an evidence artifact `evidence/<artifact id>.json` = evidence-artifact 1.1.0 `{id: <artifact id>, version "1.0.0", origin "synthetic", file {path, sha256 of the note, mediaType "text/plain"}, capturedAt: the record's adoptedAt, product null, scope: the sorted distinct equipmentInstanceId values of the record's adopted documents still in the workspace}`, with its proposal entry. `origin` is `synthetic` because only synthetic profiles reach a candidate the builder accepts (D1b RULES section 3).

The note is the UTF-8 text, with `<key>`, `<plan id>`, `<plan version>` and `<plan digest>` from the record:

```
Adopted by Tyr adoption <key> from conversion plan <plan id> <plan version> (digest <plan digest>).
The adopted documents cite this note. Tyr wrote it at adoption from the adoption record; it is not a manual review and it is no product evidence.
```

(two lines, each ending in a line feed). So every adopted document travels with the bytes it was adopted with.

## 5. Export

A selection for export that holds a document listed in any record's `generated` (by kind and id) is exported as D3b specifies (`../submission-229/RULES.md`): when one of those records is a 2.0.0 record, the proposal is 2.29.0 and its manifest is built from the evidence bytes stored with the record. A record written to the workspace without stored evidence bytes (as the cases here write records) refuses the export (`export.evidence-missing`). Selections without such a document export as before.

## 6. Cases

`cases.json` gives a scenario (`g23-temp` or `g211-recipe-a`) and one change. The standard setup on a fresh workspace store: the store is created and migrated to workspace 2.0 (revision 1); then the scenario's workspace is saved at revision 1 as an adoption save of the standard record, which gives revision 2.

- The scenario's workspace: `valid/<scenario>.workspace.json` of the D1a bundles, plus, for `g211-recipe-a`, the connection row `{"id": "syn-g211-melsec", "label": "syn-g211-melsec (synthetic)", "equipmentInstanceId": "syn-g211-press2", "accessProfileRef": "melsec-device-v1"}` (its sources are PLC sources of that connection; the D1a workspace has no connection row), plus the section `interpretationAdoptions` holding the standard record.
- The standard record: `recordVersion` `"2.0.0"`, `storage` `"workspace-commit"`, `idempotencyKey` `d3a-<scenario>`, `requestSha256` 64 times `a`, `adoptedAt` `2026-12-20T00:00:00Z`, `plan` the five pin members of the bundle's `data/interp/interp-conversion-plan.json`, `evidence` `{"plan": <SHA-256 of that file>}`, `generated` one entry per `wire/` document of the bundle (its kind, id, version and the SHA-256 of its file) in section 2 order, `citedArtifacts` the sorted distinct artifact ids those documents cite, `before` `{revision 1, workspaceSha256: Tyr's digest of the store's workspace at revision 1}`, `after` `{revision 2}`.

The D1a workspaces (2.29.0 RULES section 2) say they stand for the state right after an adoption. They are an illustration, not a state an adoption save reaches: they hold no adoption section and, for `g211-recipe-a`, no connection row. The cases add both; the D1a bundles are not changed.

Changes:

- `none`: the standard setup.
- `drop-record`: the workspace is saved without the section, as a normal save.
- `drop-connection`: no connection row is added.
- `drop-equipment`: the workspace's `equipment` is empty.
- `record-set`: one member of the standard record set (`pointer`, a JSON pointer into the record, and `value`); `also`, when given, lists more `[pointer, value]` pairs set the same way, in order.
- `record-remove-generated`: the entry of that `kind` and `id` removed from `generated`.
- `source-cite`: in the workspace (not in the record) the source definition `id` cites `artifactId` instead (its first `evidenceRefs` entry).
- `second-record`: after the standard setup, a second adoption save at revision 2 appends a second record: the standard record with the given members replaced (`members`), `before` `{revision 2, workspaceSha256: Tyr's digest of the workspace at revision 2}` and `after` `{revision 3}`.
- `normal-save-adds-record`: the standard workspace saved at revision 1 as a normal save (not an adoption save).
- `export`: after the standard setup, an export of revision 2 selecting the bundle's mapping set (no Bifrost configured).

The result of a case is `ok` or the code of sections 3 and 5. For `ok` cases with no export, the case also reports whether every adopted document's proposal entry in the workspace package has the SHA-256 of `generated` (`packageBytesEqual`) and the ids of the evidence artifacts written for the record (`notes`).
