# Editor 2.12.0 generation contracts: bounded selectors (P4-F stage C, C2b-2)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.12.0/generation-contract.schema.json`. Generator: `scripts/generate_generation_contracts_212.py` (`--check`). This version builds on `fixtures/solution-intake/generation-contract-2.11.0/RULES.md`; "as in 2.11.0 step n" applies that step with the same codes. 2.3.0 to 2.11.0 are not changed.

## 0. What changes from 2.11.0

- **`bounded-selector` is allowed** as a graph operation, besides those of 2.11.0. It picks one of its candidates by an integer index read from a source. Its out-of-range policy (`reject`, or `default-candidate` with a `defaultCandidate`) is part of the graph node.
- **No previous index.** A selector node with a `previousIndex` input is refused. In the engine it is an explicit input compared with the current index; a product that keeps its previous choice holds that as state, and state stays opaque and blocked.
- **Direct sources only.** The index and every candidate must be a source read directly (as in the P3-F selector); a candidate that is a node or graph output is refused here.
- **Selectors are declared.** Snapshot 1.1.0 has no field for a candidate order or an out-of-range policy, so the contract declares, per selector, the product node that selects, the node the index is read from, the candidate nodes in order, and the out-of-range policy, with a reviewer decision about the selecting node. The checker compares the graph with the declaration. Free-text claims stating an order or a policy are accounted but never read.
- **Selection policy.** When the pinned graphs hold a selector, `policies.selection` must be `referenced` with the field `outOfRange` (held by the first selector node in (graph id, version) and node order); otherwise it stays `not-applicable` as before.

## 1. The check, in this order (the first failing step gives the result)

1. **The document on its own**: as in 2.11.0 step 1, with `contractVersion` exactly `2.12.0`.
2. to 7.: as in 2.11.0 steps 2 to 7, with `bounded-selector` added to the graph operations allowed. The policy check keeps its place in that order (inside 2.11.0 step 7, which applies the 2.4.0 policy step) and reads as stated in section 0: with a selector in the pinned graphs, a `selection` status other than `referenced` is `editor.policy-invalid` (ref `selection`), and a field other than `outOfRange` is `editor.policy-invalid`; without one, as in 2.4.0.
8. **Value flow**: as in 2.11.0 step 8, with one more node rule. Before its inputs are computed, a `bounded-selector` node with a `previousIndex` input is `editor.selector-previous-index` (ref `<graph id>:<node id>`). Otherwise:
   - `bounded-selector`, as the workspace check does for every candidate, chosen or not: the index must be an integer type (`Int16`, `UInt16`, `Int32`, `UInt32`, `Int64`) with the known unit `1`, else `selector.index-type`; every candidate's type must equal the node's `valueType` and not be `FixedArray`, else `selector.candidate-type`; every candidate's unit must equal the node's unit and not be unknown, else `selector.candidate-unit`; `defaultCandidate` (0 when absent) must be below the number of candidates, else `selector.default-range` (all refused as `editor.graph-flow-invalid`, ref `<graph id>:<node id>:<code>`). Gives the node's type and unit; the stage is `already-engineered` when any candidate's is, else `derived` (so a later `linear` with a factor other than 1 or an offset other than 0 is `mapping.double-transform` whenever one candidate is engineered).
9. **Structure**: as in 2.11.0 step 9, where a structure node after the read may also be carried by `bounded-selector` nodes. Then, after the array elements:
   - **Selectors.** Each `structure.selectors` entry names the selecting node (`nativeNodeId`), the graph node (`graphId`, `nodeId`), the index node, the candidate nodes in order, the out-of-range policy and, with `default-candidate`, the default candidate, with a decision about the selecting node (`pin.decision-unknown`, `pin.decision-mismatch`, `editor.declaration-not-confirmed`, `editor.decision-endpoint-mismatch`), checked in entry order first. For each `bounded-selector` node among the output dependencies, in (graph id, node id) order: exactly one entry must name it; the index input must be a source bound to the declared index node; the candidates (`candidate0`, `candidate1`, ...) must be sources bound, in order, to the declared candidate nodes, with the same count; the node's `outOfRange` and `defaultCandidate` must equal the declared ones; and the selecting node must have the account `represented-by-graph` naming that graph node; else `editor.selector-mismatch` (ref `<graph id>:<node id>`). Every entry must match such a node, else `editor.selector-mismatch` (ref its selecting node).
   - Reasons, after the array-element reasons: for each selector, in that order, `selector-out-of-range-unverified:<graph id>:<node id>` and `selector-unselected-not-evaluated:<graph id>:<node id>` (both conditional). What the product does with an index outside the candidates is not known, and the engine reads only the chosen candidate, so a missing or bad candidate that is not chosen is not seen.
10. to 15.: as in 2.11.0.

## 2. Result

As in 2.11.0, with `structure` adding `selectors` (the declarations matched in step 9).

## 3. Cases

`cases.json` lists each contract with its set, decisions and context; every case uses `wire/manifest.json`. The snapshot set `synthetic-selector-raw` is written by Tyr: a recipe number register, three candidate force registers and a product step that selects one of them by the recipe number. All registers are synthetic MELSEC-style `D` registers. Index and candidates are read directly from PLC registers, as in 2.11.0.
