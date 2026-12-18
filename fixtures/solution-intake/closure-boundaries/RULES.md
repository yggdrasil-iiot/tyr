# Closure boundaries (P4-F stage A, item "native ID, ambiguous reference, missing file, unknown capture scope, cycles, evidence")

Status: rules for the implementer and the independent oracle writer. The closure is the one in `docs/P4-F-CLOSURE.md` §1–§3 and §7 (contract 1.1.0). This file states only what changes or what those sections leave implicit. Snapshot 1.0.0 is unchanged: none of the rules below apply to a 1.0.0 snapshot, and its results stay byte-for-byte the same.

Inputs: `closure-d/` (one synthetic 1.1.0 snapshot written by Tyr with `scripts/generate_closure_boundaries.py`, profile `maxReferenceDepth` 3) and `cases.json` (16 endpoints). It is not the output of an interpreter, and it says nothing about any vendor product.

## 1. Changed: what a leaf is (1.1.0)

A closure node is a **leaf** when it owns no evaluation edge (`input`, `reference`, `inherits`, `overrides`, `policy`, `external`) whose `access` is `read`, `event` or `unknown`. A node that owns only `write` edges is a leaf: a write is the node acting on something else and says nothing about where the node's own value comes from. Before this rule, any evaluation edge, including a write, kept a node from being a leaf.

## 2. New: which claims count as evidence (1.1.0)

A claim **supports** its subject node when all of these hold:
1. Its `status` is `asserted`.
2. Every claim named in `dependsOn.claimIds` supports its own subject (recursively).
3. Every edge named in `dependsOn.edgeIds` has `resolution` `resolved` and an `access` other than `unknown` (a `contains` edge has no access and counts when resolved).
4. It is not on a cycle of `dependsOn.claimIds` (a claim that depends on itself, directly or through other claims, does not support).

A claim without `dependsOn` has no dependencies. Evidence dependencies are not evaluation edges: a node or edge named only in `dependsOn` never enters the closure, is not followed, and adds no reason of its own.

## 3. Changed: unexplained leaf (1.1.0)

A leaf is explained when at least one claim about it supports it (§2). Otherwise the closure gets the reason `unexplained-leaf` with the leaf's node id as `ref`. The field the claim is about does not matter (an `address`, `scale`, `unit` or `state` claim all count). The reason code and its `ref` are the same as before; only which leaves get it changes.

## 4. Implicit before, stated here: cycles

`evaluation-cycle` is computed only over closure nodes and closure edges that are resolved and whose access is `read` or `event`.
- A node whose edge targets itself is a cycle; the `ref` is that node id.
- A loop that closes only through a `write` edge is not a cycle (the write edge is not a closure edge).
- An `event` edge can close a cycle.
- An endpoint that reaches a cycle without being on it still gets the reason, with the cycle's members as `ref`.
- An edge owned by a node at depth D is not in the closure (the node is reported `depth-limit` and not expanded), so a loop that closes only through such an edge is not a cycle.

## 5. Implicit before, stated here: capture and items without a node

- `captureScope` is the snapshot's `coverage.capture` as it is, `unknown` included. It is not a reason.
- `coverage.artifactsSkipped` adds no reason.
- An unresolved item with no `nodeId`, no `edgeId` and an empty `affectedNodeIds` (attached only by `locator`) is a reason for no endpoint; it is counted in `outsideUnresolved`.
- Known limit: a file that was not handed over shows up only through `captureScope`, `artifactsSkipped` and `outsideUnresolved` unless an edge points at it. A closure can be `complete` within what was captured while the capture is `unknown`.

## 6. Implicit before, stated here: native keys

The closure works on `nodeId`s. Two nodes that share `namespace` and `nativeId` are two nodes; each closure is computed on its own and neither is a reason for the other.

## 7. Checks outside the closure (not in the oracle)

These are checked by unit tests, not by `oracle.json`:
- `endpoint-assessment`: the `capture` axis status may not claim more than the snapshot's `coverage.capture`, in the order `unknown` < `partial` < `declared-complete`. Writing `partial` or `declared-complete` over an `unknown` snapshot is refused with `editor.axis-inconsistent`; writing less than the snapshot says is allowed. Before this rule only `declared-complete` over a lesser capture was refused.
- `generation-contract` (editor 2.2.0): when another node in the snapshot has the same `namespace` and `nativeId` as the endpoint, the contract is refused with `editor.native-key-ambiguous`, because the generated wire document binds the tag by native id.

## 8. Oracle

`oracle.json` states, for each case in `cases.json` and in the same order, the full result object of the closure in the shape of `fixtures/solution-intake/closure-1.1.0/oracle.json` (`nodeIds`, `edgeIds`, `completeness`, `reasons` sorted by code then ref, `captureScope`, `statefulNodeIds`, `structuralCycles`, `outsideUnresolved`, `eventEdgeIds`, `writeTargets`, `stateUnknownNodeIds`). It is written from this file, `docs/P4-F-CLOSURE.md` and `closure-d/` only, without reading the implementation.
