# Editor 2.10.0 virtual runs: generation contracts run on the existing preview engine (P4-F stage C, C2a)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.10.0/virtual-run.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_virtual_runs_210.py` (`--check`). Inputs: `cases.json`. Expected results: `oracle.json`, written separately.

## 0. What this is and is not

- A virtual run records what Tyr's existing preview engine gives for one generation contract (editor 2.3.0, 2.4.0, 2.5.0 or 2.7.0) on a fixed set of synthetic cases, next to the result an independent oracle expected for each case. It is an **editor** document. It is not a wire document; nothing here adopts or submits anything.
- The engine is not changed and not re-implemented. The expected results never come from the engine: they are written by a reviewer from the wire documents and the published rules, without reading the engine.
- A test verdict and a generation outcome are different things. When the oracle expects a case to be blocked (for example a value out of the member's range) and the engine blocks it, the **test matches**, and the **generation outcome is blocked**. A run whose cases all match is `passed-in-scope`: it says nothing about inputs outside its cases, about product behaviour, or about how a vendor scale text is read.
- A virtual run does not change the contract's own check result. The contract checkers of stage A still report `virtual-equivalence-not-run`; how a matching run may clear that blocker is decided in the conversion plan (C4a), and no other blocker is cleared by a run.
- Editor 2.6.0 (record mappings) is not run here: its preview path is separate and its fixed record blockers stay as they are.

## 1. Running one case on the engine

The contract's `body.assembly` names the wire documents. Each pin is checked as for the contract (raw bytes by SHA-256, wire schema of its own `schemaVersion`). The engine state is built from them:

| `assembly.shape` | Sources | Graphs | Semantic definition, target instance, mapping set |
| --- | --- | --- | --- |
| `mapping` (2.3.0) | `sourceDefinition` | none | the three pins |
| `graph`, `source` (2.4.0, 2.7.0) | `sources` | `graphs` | the three pins |
| `template-application` (2.5.0) | the `source-definition` documents in the application's `sourceSnapshots` | the `value-graph` documents in the application's `generated` | the documents of those kinds in `generated` |

The engine is then called for the contract's mapping set (the one holding `assembly.mappingId`) and `assembly.mappingId`, with the case's `samples` and, when that mapping has a `temporalPolicy`, the case's `evaluation`.

Sample forms (as the engine takes them):

- A typed source: `{"typedValue": v}`; `v` is a decimal string for `Double` and `Decimal`, a JSON integer for integer types, JSON `true`/`false` for `Boolean`.
- When the mapping has a `temporalPolicy`, each sample is wrapped: `{"value": {"typedValue": v}, "quality": "good" | "uncertain" | "bad", "sourceTimestamp": <time>, "serverTimestamp": <time>, "sequence": null}`, and the case gives `evaluation` `{"at": <time>, "triggerSequence": null}`. Without a `temporalPolicy`, `evaluation` is `null`.

**The actual result of a case**: when the engine gives a result, `{"outcome": "value", "value": <the result value>, "type": <its value type>, "unit": <its unit object>, "quality": "good" | "uncertain"}`. When it gives none, `{"outcome": "blocked", "codes": [<the sorted, distinct codes of every error-severity issue>]}`.

## 2. Comparing with the expected result

An expected result is either `{"outcome": "value", "value", "type", "unit"}` or `{"outcome": "blocked"}` with an optional `"code"`.

- A value matches when the actual outcome is `value`, the types are equal, the unit objects are equal, and the values are equal: two numbers, each a JSON integer or a decimal string, as exact decimals (`"29.50"` equals `"29.5"`, and `0` equals `"0"`); a Boolean only equals the same Boolean; any other string only equals the same string.
- A blocked expectation matches when the actual outcome is `blocked` and, if `code` is given, `code` is one of the actual `codes`.
- Anything else is a mismatch. Quality is recorded but not compared.

## 3. The document

`kind` `virtual-run`, `contractVersion` `2.10.0`, `id`, `version`, `body`, `digest`, optional `envelope`. `digest` as for every editor document.

`body`:

| Field | Meaning |
| --- | --- |
| `contract` | `{kind: "generation-contract", contractVersion, id, version, digest}` of the contract that was run; `contractVersion` is `2.3.0`, `2.4.0`, `2.5.0` or `2.7.0` |
| `engine` | `preview` |
| `cases` | 1 to 32 cases `{caseId, evaluation, samples, expected, actual, verdict}`; `verdict` is `match` or `mismatch` |
| `summary` | `{cases, matched, mismatched, valueOutcomes, blockedOutcomes}`: counts over `cases` (`valueOutcomes` and `blockedOutcomes` count the actual outcomes) |
| `status` | `passed-in-scope` when every verdict is `match`, otherwise `failed` |
| `notCovered` | always `["inputs-outside-cases", "product-behaviour", "vendor-scale-text"]` |

## 4. The check, in this order (the first failing step gives the result)

The check is given the document, the generation contract and the wire bytes the contract pins.

1. **The document on its own.** Not an object: `contract.not-an-object`. `kind` not `virtual-run`: `contract.kind-unknown`. `contractVersion` not `2.10.0`: `contract.version-unsupported`. A non-integer JSON number anywhere: `jcs.non-integer-number`. Schema: `contract.schema` (this includes a `contract.contractVersion` outside the four versions). Digest: `digest.mismatch`.
2. **The contract.** The given contract's `kind`, `contractVersion`, `id`, `version` and `digest` differ from `body.contract`, or the contract's own digest is wrong: `run.contract-mismatch`.
3. **Cases.** Two cases with the same `caseId`: `run.case-duplicate`.
4. **Wire.** A pin of the assembly whose bytes are missing or differ: the contract's own pin codes (`pin.wire-missing`, `pin.wire-mismatch`).
5. **Actual results.** Each case is run again (section 1). A stored `actual` that differs: `run.actual-mismatch`.
6. **Verdicts.** A stored `verdict` that differs from section 2: `run.verdict-mismatch`.
7. **Summary and status.** A `summary` that differs from the counts: `run.summary-mismatch`. A `status` that differs from the verdicts: `run.status-mismatch`.

A document that passes is reported as `{"ok": true, "contract": "<contractVersion>/<id>", "status": <status>, "cases": <n>, "matched": <n>, "valueOutcomes": <n>, "blockedOutcomes": <n>}`.

## 5. Fixtures

- `cases.json`: `runs`, each `{run, contract, cases}`; `contract` is a path under `fixtures/solution-intake/` to a valid contract of stage A, and each case is `{caseId, evaluation, samples}`. The wire bytes of a contract are those listed in `wire/manifest.json` of the contract's fixture folder.
- `oracle.json` (written separately): for each run and case, the expected result of section 2.
- `valid/*.json`: one virtual run per entry of `runs`, built from `cases.json`, `oracle.json` and the engine.
- `refused/*.json`: one violation each (file name says which), made from a valid run; they are checked against the same contract and wire as the run they were made from.
- `checks.json`: each refused document with the run it was made from and the code its single violation gives. These codes follow from how each variant is made; the oracle covers only the case results, which need no engine.

## 6. Not here

Record mappings (2.6.0); new structure and selection rules, word order, arrays and boundary values (C2b); the mixed template (C3a); clearing any blocker of a contract (C4a); any product or Bifrost behaviour.
