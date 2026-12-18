# Editor 2.7.0 generation contracts: claim roles, representation and unit relation (P4-F stage A, SI09)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.7.0/generation-contract.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_generation_contracts_27.py` (`--check`). This version builds on `fixtures/solution-intake/generation-contract-2.4.0/RULES.md`; "as in 2.4.0 step n" applies that step with the same codes.

## 0. What changes from 2.4.0

- Shapes: the 2.4.0 graph shape (`assembly.shape` `graph`), or one mapping whose value is one source read directly (`assembly.shape` `source`, no graph pinned, `transform` with `cast` steps only). Templates (2.5.0) and record mappings (2.6.0) are not taken.
- **Claim accounts.** Every asserted claim whose subject node is in the closure is listed once in `claimAccounts` with a role. Scale checks (2.4.0 steps 9 and 10) follow the **scale role**, not the field name `scale`. 2.3.0 to 2.6.0 look only at the field name `scale`, so a profile that writes its scale under another field name (the `synthetic-kepware-like` set writes `scaling`) passes those versions unchecked; in 2.7.0 a reviewer who confirms the scale role turns the checks on.
- **Computed results**, added to the 2.4.0 result: `representation` (how the value can be represented, with reasons), `unitRelation` (the unit claims of the closure against the output unit) and `scaleValues` (scale claims carried by the graph whose value is not compared).
- **No scale text is read.** A scale claim's value is a vendor text (`0.1`, `linear 0..4000 -> 0..1500`). Interpretation profile 1.1.0 rules hold only an id, a version and a free summary, and both synthetic profiles have none, so Tyr has no rule that gives a factor. A graph coefficient is therefore never compared with a claim; each scale claim carried by the graph is listed as `not-compared` and leaves a blocker. Comparing values is a virtual-equivalence question (stage C).
- Snapshot sets: `synthetic-pio-like` and `synthetic-kepware-like` from `fixtures/solution-intake/synthetic-1.1.0/`, read as they are, and a Tyr-written 1.1.0 set `synthetic-chain-like` in `set-chain/` with two product steps after a raw read (a scale step stating `K`, then the published tag stating `Cel`) and a word-combining step that states a word order. Each case in `cases.json` names its set, its review decisions and its context; every case uses `wire/manifest.json` and no earlier context.

## 1. The check, in this order (the first failing step gives the result)

1. **The document on its own**: as in 2.4.0 step 1, with `contractVersion` exactly `2.7.0`.
2. **Snapshot, pins and context**, 3. **Endpoint**, 4. **Closure**: as in 2.4.0 steps 2 to 4.
5. **Assembly, first part**: the context check and the wire pins of 2.4.0 step 5 (semantic definition, target instance, mapping set, each graph pin, then each source pin, in list order; a graph or source pinned twice as there). Then, if a mapping with `mappingId` exists, its `valueRef.kind` must equal `assembly.shape`, else `editor.assembly-shape-unsupported` (ref the shape); and a `source` shape with any graph pinned is `editor.graph-pins-mismatch` (ref `source`).
6. **Claim accounts**: `claimAccounts` must list exactly the asserted claims whose subject node is in the closure, each once, else `editor.claim-accounts-mismatch` (ref the endpoint). Then in claim-id order:
   - A claim whose field is `dataType`, `unit`, `scale`, `address` or `state` must take the role of the same name and carry no `decisionRef`, else `editor.claim-role-invalid` (ref the claim id).
   - A claim with any other field may take `scale`, `structure` or `other`, else `editor.claim-role-invalid`. A `decisionRef`, when present, must name a supplied decision (`pin.decision-unknown`, `pin.decision-mismatch`) that confirms as `declared-by-reviewer` (`editor.declaration-not-confirmed`) and whose target is that claim (`{"type": "claim", "id": <claim id>}`), else `editor.claim-role-invalid`. `scale` and `structure` need such a decision (`editor.claim-role-invalid` without one). `other` without one is allowed and gives the reason `claim-role-unconfirmed:<claim id>` (conditional).
   - The **scale claims** are the claims with role `scale`; the **structure nodes** are the subject nodes of claims with role `structure`.
7. **Assembly, rest, and steps 6 to 10 of 2.4.0**: the rest of 2.4.0 step 5 from "Exactly one mapping", where a `valueRef` of kind `source` is allowed (its output dependencies are no graph node and that one source, and the graph pins must then be empty), then 2.4.0 steps 6 to 10, except that "has an asserted `scale` claim" reads "is the subject of a scale claim" (step 9's linear check and step 10).
8. **Structure**: for each structure node in node-id order that is in the after-read zone: an account `represented-by-graph` is `editor.node-account-invalid` (ref the node), since no allowed op carries word order, array bounds or an element index; otherwise it gives the reason `structure-not-represented:<node id>` (unsupported). A structure node before the read is computed by the product and gives no reason.
9. **Transform order**: for each closure edge in edge-id order that is resolved and not `contains`, with owner Y and target X: when Y is in the after-read zone and both Y and X have the account `represented-by-graph`, every graph node named for Y must be a graph node named for X or depend on one (through node and graph inputs, transitively), else `editor.transform-order-mismatch` (ref Y). A product step that feeds another must be carried upstream of it.
10. **Representation** (computed). Reasons, in this order: those from step 6 (claim-id order), those from step 8 (node-id order), then those from the mapping's cast steps in step order, starting from the type before the first step (the result node's `valueType`, or the source's raw `valueType` for a `source` shape). For a step to type D from type T (no reason when D equals T):
    - D `Double`: T `Int64` or `Decimal` gives `precision:T->Double` (lossy) with rounding `half-even`, or `inexact-fault:T->Double` (conditional) with rounding `exact`; T `Int16`, `UInt16`, `Int32`, `UInt32`, `Float32`, `Float64` or `Double` gives none; any other T gives `cast-input:T->Double` (unsupported).
    - D `Int32`: T `Float32`, `Float64`, `Double` or `Decimal` gives `rounding:T->Int32` (lossy) with `half-even` or `inexact-fault:T->Int32` (conditional) with `exact`, then `overflow-unverified:T->Int32` (conditional); T `UInt32` or `Int64` gives `overflow-unverified:T->Int32`; T `Int16`, `UInt16` or `Int32` gives none; any other T gives `cast-input:T->Int32` (unsupported).
    - D `Boolean` or `String`: `cast-input:T->D` (unsupported).
    The status is the worst reason in the order `representable` < `conditional` < `lossy` < `unsupported` (`representable` with no reason). Overflow is not a loss: Tyr faults on it, and what the product does is not known, so it stays conditional.
11. **Unit relation** (computed): the values of the closure's claims with role `unit`, against the output unit (the mapping's `outputUnit` code when known, else its status): none → `unclaimed`; every value equal to it → `same`; every value equal to it or the `from` of a `unit-convert` graph node among the output dependencies whose `to` is it → `converted`; otherwise `declared-synonym` (the output unit fact then rests on a reviewer decision, as 2.4.0 step 8 already requires).
12. Contained nodes, inbound writes, policies, business fit and static fit: as in 2.4.0 steps 11 and 12.
13. **Blockers**: as in 2.4.0 step 13, with `representation:<status>` added after the static-fit blockers when the status is not `representable` (so `interpretationLoss` `none` is refused with `editor.loss-overclaimed` whenever a reason exists). After `interpretation-loss:<value>` and before `virtual-equivalence-not-run`: `scale-value-not-compared:<claim id>` for each scale claim, in claim-id order, whose subject node has the account `represented-by-graph`.

## 2. Result

As in 2.4.0, followed by `representation: {"status", "reasons": [...]}`, `unitRelation`, and `scaleValues: [{"claimId", "compared": "not-compared"}]` (the scale claims of step 13, in claim-id order).

## 3. Mapping to other vocabularies

`representation` uses the four values of EndpointAssessment's representation axis (`editor-contracts/2.0.0/endpoint-assessment.schema.json`). `interpretationLoss` stays the reviewer's declaration (`none`, `lossy`, `unsupported`, `unknown`); the only check between them is that `none` needs no reason. A declaration more cautious than the computed status stands.

## 4. Known limits of this set

- No scale value, factor or offset is compared (section 0); a graph whose factor differs from the product's passes with the blocker (case `x-coefficient`).
- A reviewer who leaves a non-standard scale field as `other` without a decision turns the scale checks off for it; the value is then conditional and cannot claim no loss (case `kep-scaling-as-other`).
- Input order and roles (left/right, low/high) are not checked: transform order looks only at which graph node depends on which.
- Ops are as in 2.4.0; word decoding, selectors and array elements are refused (`editor.graph-op-unsupported`). A word-combining step the graph cannot carry is left `not-represented` and makes the value unsupported.
- Unit relation follows one `unit-convert` step from a claimed unit to the output unit; chains of conversions are not followed.
- Declarations are a reviewer's local declarations: evidence, not proof. Fixtures are synthetic and imply no product support. Nothing generates, previews, adopts or submits with 2.7.0 yet.
