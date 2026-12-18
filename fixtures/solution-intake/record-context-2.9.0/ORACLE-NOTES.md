# Oracle notes: editor 2.9.0 record contexts

`oracle.json` was written by a separate reviewer from `RULES.md`, `cases.json`, the fixture documents and the two schemas, without reading `backend/`, `scripts/` or `frontend/`. The reviewer computed digests with a standalone helper that imports nothing from the repository; it reproduced the stored digest of every valid and context-level refused document, and only `refused/digest-mismatch.json` failed, as intended.

## First comparison

- Checks: 26 of 26 matched.
- Evaluations: 40 of 40 matched.

## Points the reviewer named

- `refused/range-type.json` (an Int32 range end `2` on a Double constant) and `refused/constant-type.json` (the string `"2"` as an Int32 value): the schema accepts an integer or a string, so both pass the schema and step 5 gives `context.constant-type`. That is the intended split: the schema keeps the shape, the check keeps the form of each type.
- `wo-null-key`: a `null` key gives only `row-null`; duplicate keys are counted only over rows whose key fields all hold a non-empty String. `wo-empty-key`: an empty String is a valid String form, so only `row-key-empty`.
- `wo-input-before-select`: a wrong row that is not the one the key would select still blocks the input stage; the select stage does not run.
- `cal-number-form`: a bound number where a Double decimal string is required gives `binding-type`; no range check follows.
- Output key order is not meaningful; `constants` lists every constant with its role and value.

No rule or fixture was changed after the comparison.
