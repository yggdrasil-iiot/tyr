# Editor 2.9.0 record contexts: one record by an explicit key, scope checks and constant roles (P4-F stage C, C1b)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.9.0/record-context.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_record_contexts_29.py` (`--check`). Cases: `cases.json`. Expected results: `oracle.json`, written separately.

## 0. What this is and is not

- A record context states how one record is taken from a virtual result set by an explicit key, which checks tie that record to the equipment and the work order it must belong to, and which constants it uses, each with a declared role. It is an **editor** document. Tyr evaluates it only in its own virtual preview with synthetic data. It is not a wire document, Bifrost does not read it, and nothing here adopts or submits anything. There is no database connection and no query.
- No record is ever chosen implicitly: no first row, no latest row, no "current" record found by search. Zero or several matching rows block the result.
- A required field that is `null`, missing or of the wrong form is never replaced by `0`, an empty string or a constant. A row that is wrong blocks the whole result set, even when another row is the one selected.
- Constants have roles. An `identity` constant (for example the equipment identifier) and a `calibration` constant are bound per application. A `business-rule` constant (for example a state code) is fixed in the document and can not be bound from outside. Constants have no observation time.
- A scope fact that Tyr can not compute (for example "this counter counts the selected work order") is a reviewer declaration. It is evidence, not a proof. A declaration that is missing or `unknown` blocks the result; it is never assumed.

## 1. The document

`kind` `record-context`, `contractVersion` `2.9.0`, `id`, `version`, `body`, `digest`, optional `envelope`. `digest` is the SHA-256 of the RFC 8785 form of the document without `digest` and `envelope` (as for every editor document). Numbers are integers only; a `Double` value is a decimal string.

`body`:

| Field | Meaning |
| --- | --- |
| `fields` | 1 to 16 result fields `{name, type, nullable}`; `type` is `Boolean`, `Int32`, `Double` or `String` |
| `keyFields` | 1 to 4 field names that together identify a row |
| `select` | `{by}`: 1 to 4 field names; the case gives one value for each, and a row matches when all of them are equal |
| `constants` | 0 to 16 constants, each `{name, role, ...}` (below) |
| `scope` | 0 to 8 scope requirements (below) |
| `time` | `{maxAgeMs}`, 1 to 86400000 |

Constants (`role`):

| `role` | Fields | Meaning |
| --- | --- | --- |
| `identity` | `type` (only `String`), `binding` `application` | identifies the equipment (or another subject) of one application; the case binds the value |
| `calibration` | `type` (`Int32` or `Double`), `unit`, `range` `{min, max}`, `revision`, `binding` `application` | a correction value bound per application; it must lie within `range` (both ends included) |
| `business-rule` | `type`, `value`, `binding` `fixed` | a value that belongs to the rule itself (for example the state code `2` for FAULT); the case can not bind it |

Any other combination (a `business-rule` with `binding` `application`, an `identity` of another type, a constant with an observation time) fails the schema.

Scope requirements (`kind`):

| `kind` | Fields | Meaning |
| --- | --- | --- |
| `field-equals` | `field`, `constant` | the selected record's `field` must equal the value of the `identity` constant `constant` |
| `declared` | `id`, `statement` | a reviewer must have declared `statement` (at most 200 characters) `confirmed` for this case |

Value forms (for a field value, a constant value or bound value, and a range end):

| Type | Form |
| --- | --- |
| `Boolean` | JSON `true` or `false` |
| `Int32` | JSON integer from -2147483648 to 2147483647 |
| `Double` | string matching `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$`, read as an exact decimal |
| `String` | JSON string of 0 to 200 characters |

A field value may also be JSON `null`; whether that is allowed depends on `nullable` (section 3).

## 2. The check, in this order (the first failing step gives the result)

Each refused fixture holds exactly one violation.

1. **The document on its own.** Not an object: `contract.not-an-object`. `kind` not `record-context`: `contract.kind-unknown`. `contractVersion` not `2.9.0`: `contract.version-unsupported`. A non-integer JSON number anywhere: `jcs.non-integer-number` (an integer beyond 2^53-1: `jcs.unsafe-integer`). Schema: `contract.schema`. Digest: `digest.mismatch`.
2. **Names.** Two fields with the same name: `context.field-duplicate`. Two constants with the same name: `context.constant-duplicate`. Two `declared` requirements with the same `id`: `context.scope-duplicate`.
3. **References.** A `keyFields` or `select.by` name, or a `field-equals` `field`, that is not a field; or a `field-equals` `constant` that is not a constant: `context.reference-unknown`.
4. **Keys.** A `select.by` name that is not in `keyFields`: `context.select-not-key`. A key field that is `nullable` or whose type is not `String`: `context.key-field`.
5. **Constants.** A `business-rule` `value`, or a `calibration` `range` end, not in the form of the constant's type: `context.constant-type`. A `calibration` range whose `min` is greater than its `max`: `context.range-empty`.
6. **Scope.** A `field-equals` whose constant is not an `identity` constant: `context.scope-role`. A `field-equals` whose field is not of type `String`: `context.scope-type`.

A document that passes is reported as `{"ok": true, "fields": [sorted field names], "keyFields": [sorted], "select": [sorted], "constants": [sorted constant names], "scope": <number of scope requirements>}`.

## 3. Evaluating one case

A case gives `evaluatedAt` (timestamp), `result` `{capturedAt, quality, rows}` (`quality` `good` or `bad`; `rows` a list of objects from field name to value), `key` (an object from field name to value), `bindings` (an object from constant name to value) and `declarations` (an object from requirement `id` to `confirmed`, `unknown` or `disputed`).

**Refused cases** (nothing is evaluated; the first that applies): the names in `key` are not exactly the names in `select.by`, or a `key` value is not a String: `case.key-shape`. A `bindings` name that is not a constant: `case.binding-unknown`. A `bindings` name that is a `business-rule` constant: `case.binding-fixed`. A `declarations` id that is not the `id` of a `declared` requirement: `case.declaration-unknown`. The result is `{"status": "refused", "code": <code>}`.

Then three stages, in order. Each stage collects **all** its reasons; the first stage that has any reason gives a `blocked` result with that stage's reasons, sorted, and later stages are not run.

**Stage `input`** (the result set and the constants):

- `result-bad` when `quality` is `bad`; `result-future` when `capturedAt` is after `evaluatedAt`; `result-stale` when `evaluatedAt` minus `capturedAt` is greater than `maxAgeMs` (in milliseconds; exactly `maxAgeMs` is valid).
- For each row, numbered from 0 as `i`: a row that is not a JSON object gives `row-shape:<i>` and nothing else for that row. Otherwise, for each name `f`: a name in the row that is not a field: `row-field-unknown:<i>:<f>`; a field absent from the row: `row-field-missing:<i>:<f>`; a `null` value of a field that is not `nullable`: `row-null:<i>:<f>`; a value that is not `null` and not in the form of the field's type: `row-type:<i>:<f>`; an empty string as the value of a key field: `row-key-empty:<i>:<f>`. Every row is checked, not only the one that would be selected.
- Duplicate keys, over the rows whose key fields all have a non-empty String value: a row whose values of all `keyFields` equal those of an earlier row gives `key-duplicate:<i>` (for the later row).
- For each `identity` or `calibration` constant: not in `bindings`: `binding-missing:<name>`; bound value not in the form of its type: `binding-type:<name>`; a `calibration` value below `range.min` or above `range.max` (compared exactly, a `Double` as an exact decimal): `binding-range:<name>`.

**Stage `select`**: the rows whose `select.by` fields equal the `key` values (exact String equality). None: `select-none`. More than one: `select-many`.

**Stage `scope`**: for each requirement: `field-equals` when the selected record's field is not equal to the bound value of the constant (a `null` field value is not equal): `scope-mismatch:<field>`; `declared` when its `id` is absent from `declarations` or `unknown`: `scope-unconfirmed:<id>`; when `disputed`: `scope-disputed:<id>`.

**Result**:

- value: `{"status": "value", "row": <0-based index of the selected row>, "record": <the selected row as given>, "constants": {<name>: {"role": <role>, "value": <bound value, or the document's value for a business-rule>} for every constant}, "reasons": []}`. A `null` field of a `nullable` field stays `null` in `record`.
- blocked: `{"status": "blocked", "stage": "input" | "select" | "scope", "row": null, "record": null, "constants": null, "reasons": [sorted reasons of that stage]}`.

Sorting is by plain string order of the reason texts.

## 4. Fixtures

- `valid/*.json`: four contexts. All use `maxAgeMs` 1000.
  - `work-order`: fields `workOrderId` (String, key), `equipmentId` (String), `productCode` (String), `rejectedCount` (Int32), none nullable; select by `workOrderId`; constants `equipmentIdentity` (identity), `stopCode` 0, `runCode` 1 and `faultCode` 2 (business-rule, Int32); scope `field-equals` `equipmentId` = `equipmentIdentity` and `declared` `counter-scope` ("completedCount counts the selected work order").
  - `plant-orders`: fields `plant`, `orderNo` (String, both keys), `quantity` (Int32); select by `orderNo` only, so several plants can match; no constants, no scope.
  - `calibrated`: fields `lineId` (String, key), `rawCount` (Int32), `note` (String, nullable); select by `lineId`; constants `lineIdentity` (identity) and `scaleFactor` (calibration, Double, unit `1`, range `"0.5"` to `"2.0"`, revision `CAL-2026-07`); scope `field-equals` `lineId` = `lineIdentity`.
  - `flags`: fields `tagId` (String, key), `enabled` (Boolean), `level` (Double, nullable); select by `tagId`; constant `defaultMode` (business-rule, String `auto`); no scope.
- `refused/*.json`: one violation each (file name says which). Three of them are boundaries in schema form: `refused/implicit-first-row.json` asks for the first row, `refused/business-rule-bindable.json` makes a business-rule constant bindable, and `refused/constant-observed-at.json` gives a constant an observation time; all three fail the schema.
- `cases.json`: `checks` (each document file, expected by the oracle as the check result) and `evaluations` (a valid context, a case, expected as the evaluation result).

## 5. Not here

How a record context, a condition rule and a generation contract join into one object, and the time skew between a record and PLC inputs (C3a); change classification (C3b); conversion plans (C4a); any wire form or Bifrost check (stage D decides); real databases, SQL or product exports.
