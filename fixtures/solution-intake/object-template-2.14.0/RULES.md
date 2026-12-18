# Editor 2.14.0 object templates: one object from PLC slots, a record context and conditions (P4-F stage C, C3a)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.14.0/object-template.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_object_templates_214.py` (`--check`). Cases: `cases.json`. Expected results: `oracle.json`, written separately. Earlier editor versions are not changed.

## 0. What this is and is not

- An **object template** says how one object is made from typed PLC input slots, one record context (editor 2.9.0, rules in `../record-context-2.9.0/RULES.md`) and condition rules (editor 2.8.0, rules in `../condition-rule-2.8.0/RULES.md`). It is an **editor** document. It is not a wire document; no intake or wire entry takes it, nothing adopts or submits it, and there is no database connection or query.
- It is a **template written by Tyr and tested on synthetic virtual inputs**. A result is a virtual test of the template. It is never a conversion candidate drawn from an interpretation, and it confirms no product behaviour, no field meaning and no time consistency between a PLC and a database. Mimir is not changed.
- Every fact the template relies on names its source, one of four kinds kept apart: `mimir-fact` (carried by a Mimir snapshot), `reviewer-declaration` (stated by a reviewer: a basis, not a proof), `synthetic` (a virtual input or rule written by Tyr) and `product-unverified` (product behaviour that cannot be checked here).
- No failed value is replaced by a default, `0`, a constant, `false` or an earlier value.

## 1. The document

`kind` `object-template`, `contractVersion` `2.14.0`, `id`, `version`, `body`, `digest`. `digest` is the SHA-256 of the RFC 8785 form of the document without `digest` (as for every editor document). Numbers are integers only.

`body`:

| Field | Meaning |
| --- | --- |
| `object` | `{name, basis}`: the object's name and its business basis (free text) |
| `members` | 1 to 16 `{name, type, unit, semanticId, meaning}`. `type` is `String`, `Int32`, `Double` or `Boolean`; `unit` a unit code (`none` for text); `semanticId` a URI; `meaning` free text |
| `slots` | 0 to 16 PLC input slots `{name, type, role, scope}`. `type` is `Boolean`, `UInt16`, `Int32` or `Double`; `role` free text; `scope` is `work-order`, `lifetime`, `instant` or `unknown` |
| `record` | `{context: <pin of a 2.9.0 record-context>}` or `null` |
| `conditions` | 0 to 8 `{name, rule: <pin of a 2.8.0 condition-rule>, inputs: {<rule input name>: <slot name>}}` |
| `derive` | one entry per member, in member order (section 2) |
| `frame` | `{maxSkewMs}`: the largest gap allowed between the times used by one evaluation (section 4) |
| `facts` | 1 to 32 `{id, statement, source}`; `source` is one of the four kinds |
| `unsupported` | 0 to 8 `{feature, reason}`: behaviour the object needs and this version cannot have. `feature` is `previous-value`, `counter-baseline`, `counter-reset`, `dynamic-key`, `cross-field-compare` or `product-script` |

A pin is `{kind, contractVersion, id, version, digest}`. The documents a template pins are given to the check and the evaluation as a set of parts, found by `(kind, id, version)`. The fixture parts are in `parts/`.

## 2. How a member is made (`derive`)

Each entry is `{member, from, ...}`, with `from` one of:

- `constant` with `constant`: a constant of the record context. Gives the constant's value as the 2.9.0 evaluation returns it (a bound value for `identity` and `calibration`, the document's value for `business-rule`).
- `record-field` with `field`: a field of the record context. Gives the selected record's value.
- `difference` with `minuend: {slot}`, `subtrahend: {field}`, `cast: "Int32"`, `rounding: "exact"`: a PLC slot minus a field of the selected record, as an exact `Int32`.
- `condition` with `condition`: the name of an entry of `conditions`. Gives the rule's value.

## 3. The check, in this order (the first failing step gives one code)

1. **The document on its own.** Not a JSON object: `contract.not-an-object`. `kind` not `object-template`: `contract.kind-unknown`. `contractVersion` not `2.14.0`: `contract.version-unsupported`. A number that is not an integer: `jcs.non-integer-number`. Schema: `contract.schema`. Digest: `digest.mismatch`.
2. **Pins.** The record pin first, then each condition pin in order. A pinned document that is not among the parts, or whose kind, contract version, id, version or digest differs from the pin: `template.pin-mismatch`. Each pinned document must then pass its own check (2.9.0 or 2.8.0); a failure returns that check's code as is (for example `digest.mismatch`).
3. **Names.** Two members with the same name or the same `semanticId`, two slots, two conditions or two facts with the same name or id: `template.name-duplicate`.
4. **Derivations.** `derive` must name the members in member order, once each: `template.derive-mismatch`. Then, for each condition in order: its `inputs` must name exactly the rule's inputs, each mapped to a slot of the template, else `template.reference-unknown`. Then, for each derivation in order: a constant, field, slot or condition it names that does not exist (a template with no record has no fields or constants): `template.reference-unknown`.
5. **Types**, for each member in order: the type the derivation gives must equal the member's type (a constant's or field's type, `Int32` for `difference`, the rule's output type for `condition`), and a `difference` needs a `UInt16` or `Int32` minuend slot and an `Int32` subtrahend field; else `template.type-mismatch`. Then for each condition in order, each slot's type must match its rule input's type (`UInt16` and `Int32` slots match an `Int32` input; otherwise the types must be equal), else `template.type-mismatch`.
6. **State.** A `difference` whose minuend slot has scope `lifetime`: `template.stateful-unsupported` (a lifetime counter needs a baseline, and its capture, reset, restart and overflow are state). Then a non-empty `unsupported` list: `template.stateful-unsupported`.

A template that passes gives `{"ok": true, "members": [<member names in order>], "sources": {"mimir-fact": n, "reviewer-declaration": n, "synthetic": n, "product-unverified": n}}`, the number of facts of each source, 0 included.

## 4. Evaluating one case

The template has passed the check. A case gives:

- `evaluatedAt`;
- `slots`: `{<slot>: {value, quality, observedAt}}`; a slot may be left out;
- `record`: a 2.9.0 case without `evaluatedAt` (`result`, `key`, `bindings`, `declarations`);
- `meaning`: `{<member>: "confirmed" | "unknown" | "disputed"}`, the reviewer's view that the member's inputs mean what the member says; a member left out is `unknown`.

Steps:

1. **Refused case.** A slot in the case that the template does not have: `case.slot-unknown`. A member in `meaning` that the template does not have: `case.member-unknown`. Then the 2.9.0 evaluation of the record context on the case's `record` with the case's `evaluatedAt`; when it refuses the case, the template case is refused with its code (for example `case.binding-fixed`).
2. **Record.** A blocked 2.9.0 result gives its reasons, each prefixed `record:` (for example `record:select-none`).
3. **Slots read by a `difference`.** For each such slot: left out is `slot-missing:<slot>`; a value of the wrong form is `slot-type:<slot>` (`UInt16` is a JSON integer from 0 to 65535; `Boolean`, `Int32`, `Double` as for a 2.8.0 input); quality other than `good` is `slot-quality:<slot>`; `observedAt` after `evaluatedAt` is `slot-future:<slot>`; older than the record context's `time.maxAgeMs` is `slot-stale:<slot>` (exactly `maxAgeMs` old is not stale). One reason per slot, the first in this order.
4. **Members**, every member, in order; one member's failure does not hide another's:
   - `constant`, `record-field`: the value from the selected record or constants; nothing more when the record is blocked (its reasons are already there).
   - `difference`: nothing more when its slot has a reason or the record is blocked. Otherwise, when the subtrahend field is negative or above the slot's value: `count-range:<member>`. Otherwise the exact difference.
   - `condition`: the 2.8.0 evaluation of the rule, its inputs taken from the mapped slots (a slot left out is an input left out) with the case's `evaluatedAt`. A blocked rule gives its reasons, each prefixed `condition:<condition name>:` (the reasons name the rule's inputs, for example `condition:opState:input-bad:alarmActive`).
5. **Frame.** Only when steps 2 and 3 gave no reason. The times are the record result's `capturedAt` and the `observedAt` of every slot that was read: the minuends of step 3, and the slots mapped to the rule inputs that the 2.8.0 evaluation lists as evaluated (an input a lazy rule did not read is not counted). When the largest minus the smallest is above `frame.maxSkewMs` (equal is allowed): `frame-skew-exceeded`. A reason from step 4 (a blocked rule, `count-range`) does not stop this step. A slot left out has no time and is not counted. A slot that only a rule reads is checked by the rule, never by step 3.
6. **Meaning.** For every member whose `meaning` is not `confirmed`: `meaning-unconfirmed:<member>` (`unknown` or left out) or `meaning-disputed:<member>`. A value that matches does not confirm a meaning.

Result: with no reason, `{"status": "value", "object": {<member>: <value>, ... in member order}, "reasons": []}`. Otherwise `{"status": "blocked", "object": null, "reasons": [<the reasons, distinct, sorted as strings>]}`. A refused case is `{"status": "refused", "code": <code>}`.

## 5. Comparing two templates

`same_definition(a, b, rename)` for two templates that passed the check; `rename` maps names used by `a` to names used by `b`. Every string in `a`'s derivations (member names excepted), slot names, condition names and inputs, and the bodies of its pinned record context and rules that equals a key of `rename` is replaced by its value; free text (`statement`, `role`, `meaning`, `basis`, `reason`) is dropped. The pinned documents' ids, versions and digests are not compared, only their bodies.

- `different`: the members differ in name, type or unit, or after renaming the derivations, the slot names and types, the conditions with their rule bodies and inputs, the record context body or the frame differ.
- `different-meaning`: all of that is equal, but a slot's scope or a member's `semanticId` differs.
- `same`: otherwise.

## 6. Fixtures

- `parts/`: the 2.9.0 `work-order` record context and the 2.8.0 `op-state-lazy` rule (copies of the C1a and C1b fixtures), the same two written with another product's names (`orders-b`, `state-b`), that rule with its two branches in the other order (`state-swapped`), and a record context changed after its digest (`orders-broken`).
- `valid/mes-a.json`: the MES production context of `docs/CANONICAL-SEMANTICS-AND-GENERATION.md` section 5: `equipmentId` from the identity constant, `workOrderId` and `productCode` from the selected record, `goodCount` = `completedCount` - `rejectedCount`, `operationState` from the lazy rule (alarm first, then run, otherwise stop). `valid/mes-b.json`: the same object with the other product's names.
- `others/`: `mes-b` with the counter slot's scope `unknown`, with `state-swapped`, and with other semantic URIs. They pass the check and are used by the comparisons.
- `refused/`: one violation each.
- `cases.json`: `checks` (every document of `valid/`, `others/` and `refused/`), `evaluations` (the cases of section 5.4 of that document and more) and `comparisons`.

## 7. Not here

Change classification and template revisions (C3b); conversion plans and how a test result may clear a blocker (C4a); storage (C4b); any wire form; a real database or product.
