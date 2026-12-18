# Editor 2.3.0 semantic contexts (P4-F stage A, first part of the item "SemanticContextContract/GenerationContract")

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.3.0/semantic-context.schema.json` with `editor-contracts/2.3.0/common.schema.json`. Generator: `scripts/generate_semantic_contexts_23.py` (`--check`).

## 0. What a 2.3.0 semantic context is

- It states the business context of **one leaf member** of a wire `semantic-definition`: what the value means, for which kind of unit, over which work scope and period, which quantity category, what a missing value or an undefined code means, and the code dictionary.
- It is **not bound to any snapshot**. The same context can serve generation contracts over different products and snapshots. A particular machine is bound later, in a generation contract (not part of this set).
- Each field carries an inline `confirmation`: `unknown` (no reviewer), or `confirmed` / `disputed` with `evidenceBasis: declared-by-reviewer`, reviewer, reason, time and at least one evidence reference. A confirmation is a local declaration: evidence, not proof, and not an approval. Evidence references are free text; nothing reads them.
- The 2.2.0 (D0) contracts and checks are unchanged. A 2.3.0 document given to the 2.2.0 checks (`interpretation_intake.check`) is refused with `contract.version-unsupported`, so adoption and submission never take one.
- These fixtures are synthetic (`syn-line-model`, synthetic reviewers). Passing says the contract can record and check such declarations, not that any real business context is confirmed.

## 1. The check, in this order (the first failing step gives the result)

1. **The document on its own.**
   - `kind` must be `semantic-context`, else `contract.kind-unknown`; `contractVersion` must be `2.3.0`, else `contract.version-unsupported`.
   - JSON number rules as for every editor document: a non-integer number is `jcs.non-integer-number`.
   - The JSON Schema: any schema error is `contract.schema` (for example an extra field, a confirmed confirmation without reviewer, an `evidenceBasis` other than `declared-by-reviewer`).
   - The JCS digest (without `digest` and `envelope`) must equal `digest`, else `digest.mismatch`.
2. **The wire semantic definition** named by `body.semanticDefinition` (a pin of kind, id, version and SHA-256 of the raw file bytes). The wire documents a case supplies are the files its manifest lists, keyed by the manifest's (kind, id, version).
   - No supplied file under the pinned (kind, id, version): `pin.wire-missing`.
   - The file's SHA-256 differs from the pin: `pin.wire-mismatch`.
   - The file's own kind, id and version differ from the pin: `pin.wire-identity`.
   - No wire schema exists at `contracts/<schemaVersion>/semantic-definition.schema.json` for the file's `schemaVersion`: `wire.schema-version-unsupported`.
   - The file fails that wire schema: `wire.schema`.
3. **The member path** must name one leaf of the definition, as the wire logical-structure paths do: member steps; after a `StructureArray` member exactly one index step whose index count equals the shape's rank and each index lies in `[lowerBound, lowerBound + size)`; a `Structure` or `StructureArray` member cannot be the last step; a leaf must be the last step; every member id must exist. Any failure: `context.member-path`.
4. **Field rules**, checked in this order against the leaf (its `valueType`, `role`, `range`):
   1. For `businessDefinition`, `identityBasis`, `period` (value = `text`, absent means unknown), `workScope`, `observation`, `quantityCategory`, `validity.absent`, `validity.undefinedCode` (value `unknown` means unknown), in this field order: an unknown value whose confirmation is not `unknown` is `context.unknown-confirmed`; a known value whose confirmation is `unknown` is `context.value-unconfirmed`.
   2. `workScope` `other` without `text`: `context.scope-text-missing`.
   3. `quantityCategory` `total`, `good` or `rejected` on a member whose role is `status` or whose valueType is not `Int32`/`Double`: `context.quantity-invalid`.
   4. `observation` `not-applicable` on a member with valueType `Int32`/`Double` and role other than `status`: `context.not-applicable-invalid`.
   5. Code dictionary entries present while its confirmation is `unknown`: `context.value-unconfirmed`. (An empty dictionary may be confirmed for a member without codes.)
   6. A member with role `status`, a dictionary confirmation other than `unknown`, and no entries: `context.code-dictionary-missing`.
   7. `validity.undefinedCode` `not-applicable` on a `status` member or with dictionary entries: `context.not-applicable-invalid`.
   8. For each entry in order: a `null` code, or a code whose JSON type does not fit the member (`Int32` needs a JSON integer in the Int32 range, `Boolean` a boolean, `String` a string; `Double` members take no codes): `context.code-type-mismatch`; a code equal to an earlier one: `context.code-duplicate`; an integer code outside a non-null member `range` (`low` ≤ code ≤ `high`): `context.code-out-of-range`.
   9. Priorities: either every entry has one or none does, and given priorities are all different; else `context.code-priority-ambiguous`.
5. **The chain of earlier contexts.** The caller supplies the earlier contexts newest first.
   - `previousContextRef` is `null` but contexts were supplied: `context.previous-unexpected`.
   - Walking back from the context: the reference names a context but none is left to take: `context.previous-missing`. The next supplied context is checked on its own (step 1); its id, version and digest must equal the reference, else `context.previous-mismatch`; its version must be lower than the one that names it (semantic version order), else `context.previous-version-order`; its semantic-definition id and its member path must be the same, else `context.previous-other-member`; it must pass steps 2 to 4 itself.
   - The **meaning** of a context is its field values without confirmations: the texts, the enum values (`workScope` with its text), the two validity values, and the dictionary entries (code, meaning, priority). A field **changed** when both contexts know it and the values differ; it is **refined** when the older one did not know it and the newer one does. A confirmation changing is neither.
   - A changed field while both members carry the same `semanticId` (URI): `context.meaning-changed-same-uri`. A new meaning needs a new URI (a new definition member); a new definition version alone is not enough.
   - Contexts supplied but not reached by the chain: `context.previous-unexpected`.
6. **Result** when every step passes: `memberId` and `semanticId` of the leaf; `businessStatus`; `unconfirmed`; `changes`.
   - `businessStatus`: the fields the member needs are `businessDefinition`, `identityBasis`, `workScope`, `observation`, `quantityCategory`, `validity.absent`; plus `period` when observation is `cumulative` or `interval`; plus `codeDictionary` and `validity.undefinedCode` when the dictionary has entries or the role is `status`. `disputed` if any needed field is disputed, else `confirmed` if all are confirmed, else `unknown`. A `confirmed` status records declarations; it proves nothing about the plant.
   - `unconfirmed`: every field (the nine above, with `codeDictionary`, named `validity.absent` and `validity.undefinedCode` for the validity pair) whose confirmation is not `confirmed`, sorted.
   - `changes`: one entry per link of the chain, newest link first: `{"from": older version, "to": newer version, "changed": [...], "refined": [...]}`, field names sorted.

## 2. Known limits of this set

- One context per leaf member. A context for a whole object (for example "goodCount and productCode belong to the same work order") is not expressible yet; it comes with the generation contracts.
- Two different confirmed contexts for the same URI are not refused here; there is no catalogue of contexts yet (storage is stage B).
- The checker does not compare a context with the wire member's own type, unit or role beyond the rules above; those stay owned by the wire definition.
