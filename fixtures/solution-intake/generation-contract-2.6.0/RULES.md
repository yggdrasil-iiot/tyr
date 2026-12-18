# Editor 2.6.0 generation contracts, record-mapping shape (P4-F stage A, third part of the item "SemanticContextContract/GenerationContract", third of three)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.6.0/generation-contract.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_generation_contracts_26.py` (`--check`). This version builds on `fixtures/solution-intake/generation-contract-2.4.0/RULES.md` and `fixtures/solution-intake/generation-contract-2.5.0/RULES.md`; "as in 2.4.0" applies that file's step with the same codes.

## 0. What changes from 2.5.0

- The value is one member of a **wire record mapping 2.22.0** (`contracts/2.22.0/record-mapping.schema.json`, `docs/P4-C-RECORD-MAPPINGS.md`, `docs/P4-E-RECORD-BROADCAST.md`): a mapping template whose slots are bound either to a field of a declared result set (`bindings`, one value per row) or to a common source (`commonBindings` with the source documents in `commonSources`, one value copied to every row). The output is always an array of objects.
- The contract pins the record mapping, its template and the **element semantic definition** the record names (`semanticDefinitionRef`). A 2.3.0 semantic context pins that same semantic definition by its wire bytes.
- The record is **compiled** with no row identity, the way the workspace compiles it (`compile(record, template, identity=None)` in `scripts/record_mappings.py`): each row binding becomes a temporary `external-value` 2.7.0 source whose `rawAddressText` is `<resultSchema.valueKey>.<fieldId>`; the common sources are taken from `commonSources`; then the template is materialized as in 2.5.0 (`docs/P6-MAPPING-TEMPLATES.md`). The compiled documents and sources are not pinned on their own. Compilation also runs the workspace's record checks (template pin, slot bindings and signatures, null policy, cardinality, selection, evidence, and for 2.22.0 the common-source pins and the rule that template mappings carry no `temporalPolicy`).
- **A row field has no snapshot 1.1.0 basis.** The snapshot's node kinds (`connection`, `group`, `tag`, `map-entry`, `operation`, `policy`, `opaque`) and claim fields (`dataType`, `unit`, `scale`) have nothing for a result set, a column, a key or a row selection. So only a member whose value reads common `solution-tag` inputs alone can pass; a member that reads a row field, alone or mixed with common inputs, is refused, and so is a member that reads a common source of another kind.
- The checker classifies **every** generated mapping (below) and the contract must list exactly that classification, so a passing contract shows which members of the record have no snapshot basis.
- Every passing contract carries two fixed blockers, counted before the interpretation-loss check: `record-selection-origin-unverified` (which rows receive the common value is decided by the result set, which is not checked) and `record-object-context-not-checked` (the business context of the record's objects is not checked). So `interpretationLoss` `none` is always refused.
- Fixtures: the snapshot set and review decisions are those of the 2.4.0 fixtures (`cases.json` names them). Wire files: the template, the element semantic definition, another semantic definition, the record and three record variants. Every case uses those, `wire/manifest.json`, the context it names and no earlier context.

## 1. Member classification

For each mapping of the compiled mapping set: the **sources its value reads** are found by following its `valueRef`: a `source` reference adds that source; a `graph` reference follows that node of that compiled graph; a node's inputs are followed the same way, a `node` input meaning the node of that id in the same graph. No op is judged here, and a reference to a missing graph or node adds nothing. Then, with "common" meaning a source listed in the record's `commonSources` and "row" meaning any other compiled source:

- no source: `no-source`;
- at least one row source and at least one common source: `mixed`;
- row sources only: `row`;
- common sources only, each with `sourceKind` `solution-tag`, `access.kind` `solution-tag` and `rawRepresentation.mode` `typed` (a field that is absent does not match): `common-solution-tag`;
- otherwise `common-other`.

Each entry is `{mappingId, memberPath, class, commonSources, rowFields}`: `commonSources` the ids of the common sources read, sorted; `rowFields` the field ids of the row sources read (the part of `rawAddressText` after the last `.`), sorted. The list is in `mappingId` order.

## 2. The check, in this order

1. **The document on its own**: kind `generation-contract`, `contractVersion` exactly `2.6.0` (`contract.version-unsupported`), number rules, schema (`contract.schema`), digest (`digest.mismatch`).
2. **Snapshot side**: as in 2.5.0 step 2.
3. **Record, template, semantic definition**: the three pins, in that order, checked as wire pins (`pin.wire-missing`, `pin.wire-mismatch`, `pin.wire-identity`, `wire.schema-version-unsupported`, `wire.schema`). Then:
   - the record's `schemaVersion` must be `2.22.0`, else `editor.record-version-unsupported` (an older record version such as a 2.20.0 object record is out of scope);
   - the record's `templateRef` must equal the template's canonical pin as in 2.5.0 step 4, else `editor.template-pin-mismatch`;
   - the record's `semanticDefinitionRef` must name the pinned semantic definition (id and version), and that definition with every `evidenceRefs` emptied must equal the template's `model`, else `editor.record-semantic-mismatch`.
4. **Compilation**: compile the record with no row identity. If compilation refuses, `editor.record-invalid` (the reference is the compiler's own code, for example `broadcast.source-pin`).
5. **Embedded documents**: each compiled document, then each compiled source, checked as in 2.5.0 step 6.
6. **Context**: `semanticContextRef` must name the supplied context (`pin.semantic-context-mismatch`); the context is checked as in its own RULES with the wire files of this set (so a context that pins the compiled semantic definition fails there with `pin.wire-missing`). The context's `semanticDefinition` must equal the assembly's `semanticDefinition` pin and its `memberPath` the assembly's `memberPath`, else `pin.semantic-context-mismatch`. Then the endpoint and the closure, as in 2.4.0 steps 3 and 4.
7. **Members**: `memberAccounts` must equal the classification of section 1 exactly, entries and order, else `editor.record-members-mismatch`. The entry whose `mappingId` is the assembly's `mappingId` is this contract's member; none is `wire.mapping-missing`. Its class `row` or `mixed` is `editor.record-member-row-bound` (reference: its first row field); `common-other` or `no-source` is `editor.assembly-shape-unsupported`.
8. **From the mapping on**: as in 2.5.0 step 9 (the compiled graphs and the compiled sources are the pool; graph nodes are named by compiled graph ids), with these policy rules instead of 2.4.0's:
   - `selection` may be `referenced`, `unknown` or `unsupported`; `not-applicable` is `editor.policy-invalid`.
   - A `referenced` policy may name: `selection` (field `selection`, on the record); `time` and `quality` (field `commonPolicy`, on the record); `error` (field `invalidValuePolicy` on the mapping, or `rowErrorPolicy` on the record); `condition` none. Any other field is `editor.policy-invalid`; a named field absent from its document is `editor.policy-reference-missing`.
   - The blockers are built as in 2.4.0, with `record-selection-origin-unverified` and `record-object-context-not-checked` appended after the static-fit blockers and before the interpretation-loss check.

## 3. Result

As in 2.4.0, plus `record`: `{"declaration": "wire-consistent", "objectContext": "not-checked", "members": {"commonSolutionTag": <the number of memberAccounts entries of class common-solution-tag>, "noSnapshotBasis": <the number of all other entries>}}` (two integers; the entries themselves are in the contract). `declaration` means only that the record passed the workspace's own record checks at compilation; no row was read and nothing was run.

## 4. Known limits of this set

- One template, one record revision; the record's `previousMappingRef` chain is not checked.
- A row-field or mixed member has no passing contract in this version. A later record-level contract could refer to 2.6.0 contracts for the members that have one.
- Common sources are not pinned apart from the record: they are bytes of the record, and compilation checks each against its `commonBindings` pin.
- Record templates written in the workspace's record screen usually carry `linear` steps in mapping transforms; such a member is refused (`editor.assembly-shape-unsupported`) as in 2.4.0.
- Fixtures are synthetic and imply no product support. No generation, preview, adoption or submission uses 2.6.0 yet.
- Scale checks look only for claims whose field is named `scale`. A profile that writes its scale under another field name (the `synthetic-kepware-like` set writes `scaling`) passes them unchecked; editor 2.7.0 checks by the scale role a reviewer gives the claim (`generation-contract-2.7.0/RULES.md`).
