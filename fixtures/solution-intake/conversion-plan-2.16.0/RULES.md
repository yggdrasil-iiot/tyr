# Editor 2.16.0 conversion plans: separate axes, candidate eligibility and stale plans (P4-F stage C, C4a)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.16.0/conversion-plan.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_conversion_plans_216.py` (`--check`). Cases: `cases.json`. Expected results: `oracle.json`, written separately. Earlier editor versions are not changed.

## 0. What this is and is not

- A **conversion plan** is a dry run: for one subject, it states on separate axes what is known about converting it to existing wire contracts, and whether it is a **candidate**. It is an **editor** document. No intake or wire entry takes it, nothing adopts or submits it, and it never passes the D0 adoption entry. A candidate is not an approval: approval stays with Bifrost, in stage D.
- A plan is computed: the same inputs always give the same plan. A stored plan is checked again against the current documents every time it is read; a plan whose inputs have changed is **stale** and refused.
- No manual exception: nothing in a plan can clear a loss or a blocker. The only blocker a plan may clear is `virtual-equivalence-not-run`, and only with a virtual run that passed (section 3).
- Conversion reuses existing wire documents only. A plan's target is the existing mapping its subject pins; a plan creates no wire document. What existing contracts cannot express (a condition rule, a record context, an object template; all editor-only by the owner's decision in C1a) is blocked as not representable.

## 1. The document

`kind` `conversion-plan`, `contractVersion` `2.16.0`, `id`, `version`, `body`, `digest`.

`body`:

| Field | Meaning |
| --- | --- |
| `subject` | the pin of a generation contract (contract versions 2.3.0 to 2.7.0, 2.11.0, 2.12.0) or of a 2.14.0 object template |
| `run` | the pin of a virtual run (2.10.0 or 2.13.0) or `null` |
| `basis` | `{resultDigest, workspace}`: the SHA-256 of the RFC 8785 form of the subject's own check result, and the workspace SHA-256 (section 4) or `null` |
| `target` | for a generation contract, its `assembly` as written in the contract; for an object template, `null` |
| `axes` | the six axes of section 2 |
| `status` | `candidate` or `blocked` |
| `blockers` | the blockers left after section 3, sorted |

A pin is `{kind, contractVersion, id, version, digest}`.

## 2. The axes

Each axis is `{status, reasons}`, `reasons` a sorted list of blockers (strings) assigned to that axis. The axes and their statuses:

| Axis | Status |
| --- | --- |
| `dependencies` | `complete` when no reason, else `incomplete` |
| `structure` | `interpreted` when no reason, else `blocked` |
| `representability` | `representable` when no reason, else `blocked` |
| `virtualTest` | `passed-in-scope`, `failed` or `not-run` (section 3) |
| `meaning` | `confirmed`, `unknown` or `disputed` |
| `approval` | always `not-requested` |

For a **generation contract**, the subject's check result (the contract version's own check, as merged; the plan never changes it) gives a list of blockers. Each blocker goes to one axis by its prefix (the text before the first `:`):

- `dependencies`: `closure`.
- `structure`: `contained`, `node-not-represented`, `stateful`, `state-unknown`.
- `representability`: `write`, `inbound-write`, `policy`, `static-fit`, `representation`, `interpretation-loss`, `scale-value-not-compared`.
- `meaning`: `business-fit` (its status is the text after `business-fit:`; the reason is listed too).
- `virtualTest`: `virtual-equivalence-not-run`.
- any other prefix (for example the 2.6.0 record reasons `record-selection-origin-unverified` and `record-object-context-not-checked`): `representability`, with the reason kept as it is (a blocker the plan cannot place is never dropped).

**Earlier contracts and value flow.** For a contract of 2.3.0 to 2.7.0 whose assembly has graphs, the plan applies the value-flow rule of 2.11.0 step 8 (`../generation-contract-2.11.0/RULES.md` section 4) to the node the mapping's `valueRef` names: at the first node the existing preview engine would refuse, the plan adds the blocker `value-flow:<graph id>:<node id>:<engine code>` to `representability`. The contract's own earlier result is kept as it is; a refused flow blocks the conversion, never the plan. 2.11.0 and 2.12.0 contracts already apply the rule in their own check.

`meaning` is `confirmed` when it has no reason. Each axis lists its reasons sorted. The split on its own (`split(blockers)`) gives, for each of the six axes, its sorted reasons, with `virtual-equivalence-not-run` left out (section 3 decides that axis).

For an **object template**, the template's own 2.14.0 check must pass. `dependencies` is `complete`; `structure` is `interpreted`; `representability` is `blocked` with the reasons `editor-only:object-template`, `editor-only:record-context` when the template pins a record context, and `editor-only:condition-rule` when it has conditions; `virtualTest` is `not-run` with the reason `virtual-equivalence-not-run`; `meaning` is `unknown` with the reason `business-fit:unknown` (a template case confirms a meaning per case, never for a conversion). `run` must be `null`.

## 3. The virtual test axis

With `run` `null`: `not-run`, reason `virtual-equivalence-not-run`.

With a run: the run document must pass its own check (2.10.0 or 2.13.0, as merged) against the subject, and its `contract` pin must equal `subject`; otherwise the plan is refused (`plan.run-mismatch`). A run whose `status` is `passed-in-scope` gives `passed-in-scope` and clears `virtual-equivalence-not-run` (no reason). A run whose `status` is `failed` gives `failed` with the reason `virtual-test-failed` in place of `virtual-equivalence-not-run`.

A run that passed covers only its cases. Its `notCovered` list stays true, so `passed-in-scope` never means equivalence for every input.

## 4. Status, blockers and the basis

- `blockers` is the sorted list of every axis's reasons.
- `status` is `candidate` when `blockers` is empty, otherwise `blocked`. (`approval` gives no reason: approval is not part of eligibility in stage C.)
- `basis.resultDigest` is the SHA-256 of the RFC 8785 form of the subject's check result (for an object template, of its 2.14.0 check result).
- `basis.workspace`: for a `candidate`, the **workspace SHA-256**: the SHA-256 of the RFC 8785 form of the sorted list of `[kind, id, version, sha256]` rows for every document given to the check. For a generation contract: the subject, the run, the snapshot, the source bundle, the profile, the semantic context, every review decision and every wire document; for an object template: the template and every part given. `sha256` is the document's `digest`, and for a wire document the SHA-256 of its bytes. For a `blocked` plan, `null`: a blocked plan pins only the subject, the run and the result digest, so a change elsewhere in the workspace does not make it stale.

## 5. The check, in this order (the first failing step gives one code)

The check is given the plan and the current documents: the subject, its check inputs, the run (when the plan names one) and the wire documents.

1. The document on its own: `contract.not-an-object`, `contract.kind-unknown`, `contract.version-unsupported`, `jcs.non-integer-number`, `contract.schema`, `digest.mismatch`.
2. **Stale**: the subject given does not match `subject` (kind, contract version, id, version, digest), or the run given does not match `run` (one is `null` and the other is not, or the pins differ): `plan.stale`.
3. The subject's own check; a refusal returns its code as is.
4. The run (section 3): `plan.run-mismatch`. For an object template, a run: `plan.run-mismatch`.
5. **Stale**: `basis.resultDigest` differs from the digest of the current check result, or `basis.workspace` differs from what sections 2 to 4 give now (the workspace SHA-256 when the status computed now is `candidate`, `null` when it is `blocked`; the plan's own `status` field does not decide this): `plan.stale`.
6. **Target**: not the subject's `assembly` (or not `null` for an object template): `plan.target-mismatch`.
7. **Computed**: `axes`, `blockers` or `status` differ from what sections 2 to 4 give: `plan.mismatch`.

A plan that passes gives `{"ok": true, "status": <status>, "blockers": [...], "axes": {<axis>: <status>}}`.

## 6. Fixtures and expected results

Subjects are merged generation contracts of `../generation-contract-<version>/` (a case of its `cases.json`), with a merged run of `../virtual-run-2.10.0/valid/` or `../virtual-run-2.13.0/valid/` where the case names one, and the C3a object template `../object-template-2.14.0/valid/mes-a.json` with the parts of `../object-template-2.14.0/parts/`. `valid/` holds one plan per subject; `refused/` holds plans with one violation each. In `cases.json`, each case names a plan and, in `given`, the documents as they are now: a stale case gives a plan of `valid/` with documents that have changed since. `given.context` replaces the case's semantic context; `given.extraWire` adds one wire document (`value-graph`, `synthetic/c4a/unpinned-graph`, `1.0.0`, bytes `{"synthetic": "a wire document no contract pins"}`) that no contract pins; `given.editReason` appends ` (edited)` to the `reason` of the contract's first `claimAccounts` entry and `given.editRun` sets `expected.value` of the run's first case to `"0"`, each document then restamped (same id and version, another digest). `splits` lists blocker lists for `split()` alone, some of which no merged fixture gives.

An expected result is `{"ok": true, "status": ..., "blockers": [...], "axes": {<axis>: <status>}}` or `{"code": <code>}` for a case, and the object of section 2 for a split.

## 7. Not here

Storage of plans in the sidecar, interrupted writes and retries (C4b); adoption, receipts and duplicate adoption (stage D); a wire form for conditions and records (stage D decides).
