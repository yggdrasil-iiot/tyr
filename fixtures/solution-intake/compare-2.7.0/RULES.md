# Comparing two editor 2.7.0 generation contracts (P4-F stage A, SI02)

Status: rules for the implementer and the independent oracle writer. Generator: `scripts/generate_compare_27.py` (`--check`). Contracts follow `fixtures/solution-intake/generation-contract-2.7.0/RULES.md`.

## 0. What this is

SI02: two virtual formats describe the same value. `synthetic-oven-tag-like` (folder `set-oven-tag/`) publishes the engineered tag `Oven1.Temp`; `synthetic-oven-register-like` (folder `set-oven-register/`) publishes a raw register `Ch1.Oven1.TempReg` and the engineered tag `Ch1.Oven1.Temperature` computed from it with a scale of `0.1`. Each format has its own snapshot, native nodes and contract. A comparison says whether two contracts are candidates for the same input; it merges nothing, keeps each side's snapshot and native key, and never decides that the two are the same: that stays a reviewer's explicit decision. No new refusal code is added.

## 1. Each pair, in this order

1. **Each side is checked first** with the checker of its own version (side a, then side b): a 2.7.0 contract with `check_generation_contract_27`, the 2.4.0 contract of the version case with `check_generation_contract_24`, each with the snapshot set, decisions, context and wire its side names (`wire/manifest.json` unless the side names another). A refusal there is the pair's result. Every side in `pairs.json` passes its check.
2. **Version**: side a, then side b, must have `contractVersion` `2.7.0`, else `contract.version-unsupported`.
3. **Key** (from each contract and its pinned wire documents, all pins read from `wire/manifest.json`): `semanticDefinition` (the assembly's pin: id, version, sha256), `memberPath`, `semanticContext` (the body's `semanticContextRef`: id, version, digest), `targetInstance` (the assembly's pin: id, version, sha256) and `equipment` (the pinned target instance's `equipmentInstanceId`). `differs` lists the key parts that are not equal, in that order.
4. **Relation**: `not-comparable` when `differs` is not empty. Otherwise `candidate` when both results have `staticFit` `type` and `unit` equal to `match`; else `different-output`. The member is the same, so with both static fits `match` both outputs are the member's `valueType` and `unit`; two outputs that are equal to each other but not to the member (both `Int32`, say) are `different-output`.
5. **Confirmation**: how many of the two results have `businessContextFit` `confirmed`: `none`, `one` or `both`.
6. **Sides**: for each side, `contract` (id, version, digest), `snapshotDigest` (the body's `snapshotRef.digest`), `endpoint` (the body's `endpoint.nodeKey`, as written), `output` (`valueType` and `unit`: the `wireValue` of the contract's value facts whose target is the output), `representation` (the result's `representation.status`) and `businessContextFit` (from the result). The two are listed in ascending order of contract digest, so the result does not depend on which side is a.
7. **Input transform**, information only: `{"compared": "not-compared", "differences": [...]}`. For each side: `inputStage` is the sorted list of the pinned sources' `inputStage`; `ops` is, for the graph shape, the sorted list of `op` of the graph nodes the mapping's result node depends on (itself included, through node and graph inputs), followed by `cast:<to>` for each cast step of the mapping in step order (`ops` is only the cast steps for the source shape); `representation` is the result's status. `differences` lists, in the order `inputStage`, `ops`, `representation`, the parts that are not equal. It is computed for every comparable or not-comparable pair. It is never a verdict: without comparing coefficients it would always be unknown.

## 2. Result

`{"relation", "differs", "confirmation", "sides", "inputTransform"}`, or `{"refused": code}`.

## 3. Known limits of this set

- A review decision is about a node of one snapshot, not about a target instance. In the case `same-tag-other-equipment` the contract for another oven reuses the decisions about `Oven1.Temp` that back the contract for the first oven; both pass, and the comparison is `not-comparable` only because the target and equipment differ.
- Two contracts with the same output and different scale factors are still `candidate`; no coefficient is compared (stage C).
- Only two sides are compared at a time; no grouping over many contracts.
- Fixtures are synthetic and imply no product support.
