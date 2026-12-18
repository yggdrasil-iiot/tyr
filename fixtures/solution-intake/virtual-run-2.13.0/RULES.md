# Editor 2.13.0 virtual runs: 2.11.0 and 2.12.0 contracts on the preview engine, with codes, losses and selections (P4-F stage C, C2b-3)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.13.0/virtual-run.schema.json`. Generator: `scripts/generate_virtual_runs_213.py` (`--check`). Inputs: `cases.json`. Expected results: `oracle.json`, written separately. This version builds on `fixtures/solution-intake/virtual-run-2.10.0/RULES.md`; "as in 2.10.0" applies that text unchanged. 2.10.0 is not changed.

## 0. What changes from 2.10.0

- **Contracts run**: generation contracts of editor 2.11.0 and 2.12.0 only (the PLC word, array, scattered member and selector contracts). Earlier contracts stay with 2.10.0.
- **More is compared.** A blocked case is compared by the exact set of its error codes, not by one optional code. A value is also compared by its losses (the engine's loss codes, for example `loss.rounding` and `loss.precision`) and by the selections the engine made.
- **More is recorded and stated as not covered.** Warnings are recorded but not compared. `notCovered` names, besides the 2.10.0 items, `product-overflow` (what the product does when a value does not fit), `product-out-of-range-index` (what the product does with an index outside the candidates) and `unselected-candidates` (the engine reads only the chosen candidate).
- Everything else in 2.10.0 section 0 holds: an editor document, the engine unchanged, a matching case is a test result and not a generation result, a run changes no contract's check result and clears no blocker (C4a).

## 1. Running one case on the engine

As in 2.10.0 section 1 for the `graph` and `source` shapes. PLC sources take their samples as bytes: `{"bytesHex": "<hex>"}`, little-endian words as the source's `rawRepresentation` says; every 2.11.0 and 2.12.0 mapping has a `temporalPolicy`, so each sample is wrapped as in 2.10.0 and the case gives `evaluation`.

**The actual result of a case**, with `losses`, `warnings` (the sorted, distinct codes of every issue of severity `loss` and `warning`) and `selections` (for each selection the engine reports, in its order: `{selector, requestedIndex, selectedIndex, defaultUsed}`, where `selector` is `<graph id>/<node id>` of the selector node; an empty list when it reports none). When a graph node fails while the graph is evaluated (for example a selector index outside the candidates), the engine reports the node's code and also `mapping.input-invalid` for the mapping that reads the graph; both are in `codes`. A sample refused by the mapping's temporal policy before evaluation (missing, bad, stale) gives only the temporal code.

- When the engine gives a result: `{"outcome": "value", "value", "type", "unit", "quality", "losses", "warnings", "selections"}`.
- When it gives none: `{"outcome": "blocked", "codes", "losses", "warnings", "selections"}`, `codes` being the sorted, distinct codes of every error-severity issue.

Every case of a run is listed in `cases.json`; a case may leave out the sample of a source, which the engine then reads as missing.

## 2. Comparing with the expected result

An expected result is either `{"outcome": "value", "value", "type", "unit", "losses", "selections"}` or `{"outcome": "blocked", "codes"}` (at least one code).

- A value matches when the actual outcome is `value`, the types, units and values match as in 2.10.0 section 2, `losses` are equal and `selections` are equal (same entries, same order).
- A blocked expectation matches when the actual outcome is `blocked` and `codes` are equal.
- Anything else is a mismatch. Quality and warnings are recorded but not compared.

## 3. The document

As in 2.10.0 section 3, with `contractVersion` `2.13.0`; `body.contract.contractVersion` is `2.11.0` or `2.12.0`; the case forms of sections 1 and 2; `summary` adds `lossyOutcomes` (cases whose actual outcome is `value` with at least one loss); `notCovered` is always `["inputs-outside-cases", "product-behaviour", "vendor-scale-text", "product-overflow", "product-out-of-range-index", "unselected-candidates"]`.

## 4. The check

As in 2.10.0 section 4, with `contractVersion` `2.13.0` in step 1 and sections 1 to 3 of this file in steps 5 to 7. A document that passes is reported as in 2.10.0 with `"lossyOutcomes": <n>` added.

## 5. Fixtures

- `cases.json`: `runs`, each `{run, contract, cases}`, as in 2.10.0. Contracts are the valid 2.11.0 and 2.12.0 contracts and three more under `contracts/`.
- `contracts/`, `wire/`, `contexts/`, `decisions.json`: three more 2.11.0 contracts written by Tyr on the 2.11.0 snapshot set, so that the engine's cast to `Int32` can overflow or round: `count-int` (the joined words, cast to `Int32` with rounding `half-even`), `temp-int` (the scaled temperature, cast to `Int32` with `half-even`) and `temp-int-exact` (the same with rounding `exact`). Their members are `Int32`; they pass the 2.11.0 check with this folder's `wire/`, `contexts/` and `decisions.json` and the 2.11.0 snapshot set.
- `oracle.json` (written separately), `valid/`, `refused/`, `checks.json`: as in 2.10.0.

## 6. Not here

Product behaviour on overflow, on an index outside the candidates and for unselected candidates (stated in `notCovered`); signed or Float32 word pairs; earlier contract versions (2.10.0); clearing any blocker of a contract (C4a).
