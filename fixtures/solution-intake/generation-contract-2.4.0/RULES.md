# Editor 2.4.0 generation contracts, graph shape (P4-F stage A, third part of the item "SemanticContextContract/GenerationContract", first of three)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.4.0/generation-contract.schema.json`, using the shared definitions of `editor-contracts/2.3.0/common.schema.json`. Generator: `scripts/generate_generation_contracts_24.py` (`--check`). This version builds on the 2.3.0 rules in `fixtures/solution-intake/generation-contract-2.3.0/RULES.md`; a step that says "as in 2.3.0" applies the step of that file with the same codes.

## 0. What changes from 2.3.0

- 2.3.0 takes one shape, a mapping whose value is one source reading the endpoint's own tag. That shape stays on 2.3.0 and is not accepted here. 2.4.0 takes the **graph** shape: one mapping whose `valueRef` is a node of a value graph (`{"kind": "graph", "graphRef", "nodeId"}`).
- A source of the graph reads a snapshot node that need not be the endpoint. What the product computes after that read must then be carried by the graph. The checker splits the closure into three **zones** and checks each node's account against its zone.
- It still runs nothing: no graph evaluation, no preview, no virtual case. `virtualEquivalence` is always `not-run`.
- The fixtures use their own Tyr-written 1.1.0 snapshot set, `synthetic-calc-like` (folder `set/`), because the `synthetic-pio-like` set has no resolved calculation with two inputs. Wire documents, contexts (2.3.0), review decisions and contracts are synthetic. Every case uses `set/`, `decisions.json`, `wire/manifest.json`, the context the case names and no earlier context.

## 1. The check, in this order (the first failing step gives the result)

1. **The document on its own**: kind `generation-contract` (`contract.kind-unknown`), `contractVersion` exactly `2.4.0` (`contract.version-unsupported`), number rules (`jcs.non-integer-number`), schema (`contract.schema`), digest (`digest.mismatch`).
2. **Snapshot, pins and context**: as in 2.3.0 step 2 (snapshot 1.1.0 only, pinned documents, decisions, `snapshotRef`, `bundleRef`, `profileRef`, `semanticContextRef`, then the context's own check).
3. **Endpoint**: as in 2.3.0 step 3.
4. **Closure**: as in 2.3.0 step 4 (closure, closure digest, capture scope, exclusions).
5. **Assembly**, in this order:
   - The assembly's semantic definition pin and member path must equal the context's (`pin.semantic-context-mismatch`).
   - Wire pins are checked as in 2.3.0 (`pin.wire-missing`, `pin.wire-mismatch`, `pin.wire-identity`, `wire.schema-version-unsupported`, `wire.schema`), in the order semantic definition, target instance, mapping set, then each graph pin in list order, then each source pin in list order. A graph pinned twice is `editor.graph-pins-mismatch`; a source pinned twice is `editor.input-pins-mismatch`.
   - Exactly one mapping with `mappingId` (`wire.mapping-missing`). Its `valueRef.kind` must be `graph`, else `editor.assembly-shape-unsupported` (ref `source` for a direct source). Its `transform` may contain only `cast` steps, else `editor.assembly-shape-unsupported` (ref `transform`): every computation sits in the graph. Its `memberPath` must equal the assembly's (`wire.member-path-mismatch`). The mapping set must name the target, and the target the semantic definition (`wire.target-mismatch`).
   - **Graph pins**: starting from the result graph (`valueRef.graphRef`), every graph reachable through a graph reference of any node (`{"kind": "graph", ...}` in a node's `inputs`), used by the result or not, must be pinned; a reference to a graph that is not pinned is `editor.graph-pins-mismatch`. The set of pinned graphs must equal the reachable set exactly, else `editor.graph-pins-mismatch`. Graphs are identified by (id, version).
   - **Output dependencies**: from the result node, follow its inputs: `node` within the same graph, `graph` into the referenced graph and node, `source` collects a source (id, version). A node that does not exist is `wire.graph-node-missing`; a cycle is `wire.graph-cycle`. Every node reached must have an op in `identity`, `linear`, `add`, `subtract`, `multiply`, `divide`, `unit-convert`, `clamp`, `sqrt`, else `editor.graph-op-unsupported` (word decoding needs raw 16-bit inputs a typed solution tag cannot give; selectors and array elements need policies this version does not carry).
   - **Source pins**: the set of pinned sources must equal the sources the result node depends on, else `editor.input-pins-mismatch`.
   - All of the mapping set, the target, every pinned graph and every pinned source share one `equipmentInstanceId` (`wire.equipment-mismatch`).
   - For each source, in (id, version) order: `sourceKind` and `access.kind` `solution-tag` with a `typed` raw representation (`editor.assembly-shape-unsupported`; a source with no `sourceKind`, such as a 2.2.0 PLC register source, fails this test, case `source-plc-register`); the profile supports its solution name and version (`wire.solution-unsupported`); `status` `ready` (`wire.source-not-ready`).
   - The member path must name a leaf of the semantic definition (`context.member-path`).
6. **Inputs**, for each source in (id, version) order: the snapshot nodes whose namespace is the endpoint's namespace and whose `nativeId` equals the source's `access.tagPath`: none is `wire.tag-path-mismatch`, more than one `editor.native-key-ambiguous`, one of kind `connection`, `group`, `policy` or `opaque` `editor.input-node-kind-unsupported` (added 2026-12-18 with case `input-node-connection`; values are read from `tag`, `map-entry` and `operation` nodes, a Tyr rule from the fixtures, not a Mimir norm), one outside the closure `editor.input-outside-closure`. `inputBindings` must list exactly the pairs (source id, that node), once each (`editor.input-bindings-mismatch`). The bound nodes are the **inputs**.
7. **Zones**, computed. Closure edges are the edges in the closure's `edgeIds` that are resolved, from owner to target.
   - `input`: the input nodes.
   - `after-read`: the nodes reached from the endpoint through closure edges without entering an input node, the endpoint included (empty when a source reads the endpoint itself).
   - `before-read`: every other closure node.
   - For each input x (node-id order), `reach(x)` is x and every node reached from x through closure edges. If another input lies in `reach(x)`, the contract is refused with `editor.input-nested` (ref x): one input already contains the other.
8. **Value facts.** The required facts are, for each source, `valueType` and `unit` with target `{"kind": "input", "sourceId"}`, and for the output, `valueType` and `unit` with target `{"kind": "output"}`. A fact given twice is `editor.value-fact-duplicate`; a fact whose target names no pinned source is `editor.value-fact-unknown-target`; a missing fact `editor.value-fact-missing` (the first missing in the order below). Duplicates and unknown targets are found in list order before missing facts. Then for each fact in this order: input facts (by source id) before output facts, and within each target `unit` before `valueType`:
   - `wireValue` must equal the wire (`editor.value-fact-wire-mismatch`): input `valueType` = the source's `rawRepresentation.valueType`; input `unit` = the source's `unit` code when known, else its status; output `valueType` = the `to` of the mapping's last `cast` step, or the result node's `valueType` when there is no cast; output `unit` = the mapping's `outputUnit` code when known, else its status.
   - **Scope** of claims: an input fact's scope is `reach(x)` of its input node; the output facts' scope is the `after-read` zone. `claimsConsidered` must list, once each, exactly the asserted claims whose subject node is in the scope and whose subject field is `dataType` (for `valueType`) or `unit` (for `unit`), else `editor.claims-unaccounted`.
   - A claim basis is allowed only when its ids are among the considered claims, all considered claims carry the same value and that value equals `wireValue`, else `editor.value-fact-basis-invalid`.
   - A decision basis must name a supplied, confirming, `declared-by-reviewer` decision (codes as in 2.3.0) about the fact's own node: the input node for an input fact, the endpoint for an output fact (`editor.decision-endpoint-mismatch`).
9. **Node accounts.** Every closure node, the endpoint included, exactly once (a node listed twice or a missing or extra node: `editor.node-accounts-mismatch`). Then in node-id order:
   - The account must be allowed in the node's zone (`editor.node-account-invalid`): `input` → `source-input`; `after-read` → `represented-by-graph` or `not-represented`; `before-read` → `claim-considered`, `computed-by-product` or `not-represented`. A node computed after the read cannot be "computed by the product": the source reads before it.
   - `claim-considered` only for a node that is the subject of a considered claim of some fact (`editor.node-account-invalid`).
   - `graphNodes` is present exactly when the account is `represented-by-graph`, and `decisionRef` only then (`editor.node-account-invalid`).
   - `represented-by-graph` needs a `decisionRef` (`editor.node-account-invalid`) naming a supplied, confirming, `declared-by-reviewer` decision about **that node** (codes as in 2.3.0), and every named graph node (graph id, node id) must be among the output dependencies (`editor.node-account-invalid`). If the node has an asserted `scale` claim, at least one named graph node must be a `linear` node, else `editor.scale-not-represented`; those linear nodes are **named for scale**.
10. **Scale applied twice**: for each input node (by source id) that has an asserted `scale` claim of its own (the product already scales the tag the source reads): the source's `inputStage` must be `already-engineered` (`editor.scale-applied-twice`, ref the node), and every `linear` node among the output dependencies whose upstream sources include this source must be named for scale, else `editor.scale-applied-twice` (ref `graphId:nodeId`, the first in (graph id, node id) order).
11. **Contained nodes, inbound writes, policies, business fit**: as in 2.3.0 steps 8–11, with the mapping's own fields for policy references.
12. **Static fit** (computed): `type` is `match` when the output valueType (step 8) equals the member's, else `mismatch`; `unit` as in 2.3.0.
13. **Blockers**: as in 2.3.0 step 13 (node accounts in node-id order), including the `editor.loss-overclaimed` refusal.

## 2. Result

When every step passes: `{"closure", "zones": {"input": [...], "after-read": [...], "before-read": [...]} (node ids sorted), "staticFit", "businessContextFit", "contextStatus", "interpretationLoss", "virtualEquivalence": "not-run", "blockers"}`, the other keys as in 2.3.0.

## 3. Known limits of this set

- Ops are limited to the listed nine; decode, selectors and array elements are refused.
- The snapshot set has no scaled node after the read that sits on a path from a scaled input, so a linear node named for scale on such a path is not exercised by a fixture.
- A graph's own structure (types between nodes, units of intermediate nodes) is the wire schema's and the graph checker's concern, not re-checked here; only the output's type and unit are read.
- Declarations are a reviewer's local declarations: evidence, not proof. Fixtures are synthetic and imply no product support.
- Scale checks look only for claims whose field is named `scale`. A profile that writes its scale under another field name (the `synthetic-kepware-like` set writes `scaling`) passes them unchecked; editor 2.7.0 checks by the scale role a reviewer gives the claim (`generation-contract-2.7.0/RULES.md`).
