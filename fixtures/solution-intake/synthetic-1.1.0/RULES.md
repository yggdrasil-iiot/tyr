# Synthetic scenario sets (P4-F stage A, item "synthetic-pio-like / synthetic-kepware-like inputs and oracle")

Status: rules for the implementer and the independent oracle writer. This set adds no new closure rule. It applies the closure of `docs/P4-F-CLOSURE.md` §1–§3, §7 and §8 (contract 1.1.0, including the boundary rules of `fixtures/solution-intake/closure-boundaries/RULES.md`) to two larger scenario sets, and states which part of each SI in `docs/P4-F-SOLUTION-INTERPRETATION.md` §10 belongs to stage A on Tyr's side.

## 0. What these sets are and are not

- `synthetic-pio-like/` and `synthetic-kepware-like/` are 1.1.0 snapshots (with bundle and profile) written by Tyr with `scripts/generate_synthetic_profiles.py`. They are **virtual profiles**: not the export format of PIO, Kepware or any product, not the output of an interpreter, and no artifact bytes are shipped. Node names imitate no product syntax beyond plain dotted names.
- `mimir-pio-like` and `mimir-kepware-like` in `cases.json` name Mimir's own synthetic sets, kept as byte copies under `fixtures/solution-intake/mimir-1.1.0/valid/` and never edited here.
- Passing these cases says how Tyr judges a given snapshot. It says nothing about whether an interpreter would produce that snapshot from a real file (that is Mimir's test), and nothing about product support.

## 1. Expected result per case

For each case (`set`, `endpoint`) in `cases.json`, in order, `oracle.json` states:
- `closure`: the full closure result object for that endpoint with the profile's `maxReferenceDepth`, in the shape of `fixtures/solution-intake/closure-1.1.0/oracle.json`.
- `blockers`: the conversion blockers of that closure (`docs/P4-F-CLOSURE.md` §7), as a list of `{"kind", "ref"}` in this order: every `writeTargets` entry as `{"kind": "write", "ref": <edgeId>}` in `writeTargets` order, then every `statefulNodeIds` entry as `stateful`, then every `stateUnknownNodeIds` entry as `state-unknown`.
- `candidateEligible`: `true` only when `closure.completeness` is `complete` and `blockers` is empty. This is the closure part of the plan check; a candidate plan also needs the assessment axes (meaning, representation, virtual equivalence), which these sets do not decide.

## 2. Contained nodes (known limit, decided in the contract pull request)

A node reached from the endpoint only through `contains` is outside the closure, so its writes and state are not blockers (for example `n.p-mode` and its contained `n.p-mode-script`). A contained node that computes the endpoint's value is modelled with an `input` edge as well (`n.p-count`, `n.p-reset`), and then it is in the closure. Whether a general generation contract must refuse an endpoint with contained opaque, stateful or writing nodes unless the reviewer shows they take no part in the value is decided in the semantic and generation contract pull request, not here.

## 3. SI trace

`si-trace.json` lists, for each SI with a stage A part on Tyr's side, the cases and the test methods that cover that part, and what is left to other stages or to Mimir. A test checks that every case it names is in `cases.json`, every case in `cases.json` is named by at least one SI, and every test it names exists.

## 4. Oracle

`oracle.json` is written from this file, `docs/P4-F-CLOSURE.md`, `fixtures/solution-intake/closure-boundaries/RULES.md` and the snapshots only, without reading the implementation.
