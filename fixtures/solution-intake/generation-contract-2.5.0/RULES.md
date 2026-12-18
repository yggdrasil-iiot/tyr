# Editor 2.5.0 generation contracts, template-application shape (P4-F stage A, third part of the item "SemanticContextContract/GenerationContract", second of three)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.5.0/generation-contract.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_generation_contracts_25.py` (`--check`). This version builds on `fixtures/solution-intake/generation-contract-2.4.0/RULES.md`; "as in 2.4.0" applies that file's step with the same codes.

## 0. What changes from 2.4.0

- The value comes from a **mapping template** (wire `mapping-template` 2.19.0) applied by a **template application** (wire `template-application` 2.19.0). The contract pins those two documents. The generated semantic definition, target, graphs and mapping set are **not pinned on their own**: they are read from the application's `generated` list, which must equal what the template produces for the application. The sources are the application's `sourceSnapshots`.
- What the template produces is defined by Tyr's workspace materialization (`docs/P6-MAPPING-TEMPLATES.md`): generated ids and versions are derived from the application id and revision; template source references are replaced by the bound sources; graph references by the generated graph ids; evidence references by the sources' evidence; each generated mapping id is `reuse-<applicationId>-b` followed by the first 12 hex digits of SHA-256 of the canonical JSON of its member path. A slot whose bound source has a different signature makes the application invalid.
- The **bytes** of an embedded document are its saved form: JSON with indent 2, UTF-8, `\n` line ends, a final newline (the form of every wire file in these fixtures). A 2.3.0 semantic context pins the generated semantic definition by the SHA-256 of those bytes.
- From the mapping on, the checks are those of 2.4.0 with two differences: the generated graphs and the source snapshots are a **pool** (graphs or sources the value does not need may be present), and the mapping may read **one source directly** (`valueRef.kind` `source`) with cast steps only, in which case there are no graph nodes and the output type is the last cast's `to`, or the source's raw value type without a cast.
- The template's and application's revision chains (`previousTemplateRef`, `previousApplicationRef`) are not checked: whether the pinned application is the latest revision is unknown here.
- Fixtures: the snapshot set and review decisions are those of the 2.4.0 fixtures (`cases.json` names them). Wire files are the template and four applications. Every case uses those, `wire/manifest.json`, the context it names and no earlier context.

## 1. The check, in this order

1. **The document on its own**: kind `generation-contract`, `contractVersion` exactly `2.5.0` (`contract.version-unsupported`), number rules, schema (`contract.schema`), digest (`digest.mismatch`).
2. **Snapshot side**: snapshot 1.1.0, pinned documents, decisions, `snapshotRef`, `bundleRef`, `profileRef` as in 2.4.0 step 2 (the endpoint and closure come later, step 7).
3. **Template and application**: the template pin, then the application pin, checked as wire pins (`pin.wire-missing`, `pin.wire-mismatch`, `pin.wire-identity`, `wire.schema-version-unsupported`, `wire.schema`).
4. **Template reference**: the application's `templateRef` must be `{id, version, sha256}` of the pinned template, where `sha256` is SHA-256 of the template's canonical JSON (keys sorted, separators `,` and `:`, UTF-8, non-ASCII kept), else `editor.template-pin-mismatch`. This is not the byte SHA of the wire file.
5. **Materialization**: produce the generated documents from the template and the application. If the materialization itself refuses (for example a slot bound to a source of another signature, missing bindings, a source not ready), the contract is refused with `editor.template-invalid`. If the produced list differs from the application's `generated`, `editor.template-materialization-drift`.
6. **Embedded documents**: each generated document, then each source snapshot, is checked against the wire schema of its own `schemaVersion` using its saved-form bytes (`wire.schema-version-unsupported`, `wire.schema`); two embedded documents with the same kind, id and version are `editor.template-embedded-duplicate`.
7. **Context**: `semanticContextRef` must name the supplied context (`pin.semantic-context-mismatch`); the context is checked as in its own RULES with the generated documents' bytes as the only wire files (so a context that pins any other semantic definition fails there with `pin.wire-missing`). Then the endpoint and the closure, as in 2.4.0 steps 3 and 4.
8. **Assembly**: the context's semantic definition must be the generated one (id and version) and the assembly's `memberPath` must equal the context's, else `pin.semantic-context-mismatch`. The application's `equipmentInstanceId` must equal the generated mapping set's (`wire.equipment-mismatch`).
9. **From the mapping on**: as in 2.4.0 step 5 from "Exactly one mapping with `mappingId`" to the end, and steps 6 to 13, with these changes:
   - `valueRef.kind` may be `graph` or `source`; anything else is `editor.assembly-shape-unsupported`. The transform may contain only `cast` steps.
   - Graph pins: every graph the result graph refers to must be among the generated graphs (`editor.graph-pins-mismatch`); other generated graphs are allowed.
   - Sources: every source the value depends on must be among the source snapshots (`editor.input-pins-mismatch`); only those sources are the inputs, the others are ignored.
   - A graph node is named in node accounts by its **generated** graph id.

## 2. Result

As in 2.4.0.

## 3. Known limits of this set

- One template, one revision. Revision chains are not checked.
- A generated document that fails its wire schema cannot be produced from a template that passes the workspace's own checks, so step 6 is not exercised by a fixture.
- Source views (`viewOf`) and non-solution-tag slots are refused as in 2.4.0 (`editor.assembly-shape-unsupported`) when the value depends on them; no 2.5.0 fixture has one (the shared check is exercised by the 2.4.0 case `source-plc-register`).
- Fixtures are synthetic and imply no product support.
- Scale checks look only for claims whose field is named `scale`. A profile that writes its scale under another field name (the `synthetic-kepware-like` set writes `scaling`) passes them unchecked; editor 2.7.0 checks by the scale role a reviewer gives the claim (`generation-contract-2.7.0/RULES.md`).
