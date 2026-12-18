# Editor 2.15.0 template changes and applications: what a change keeps, what it needs (P4-F stage C, C3b)

Status: rules for the implementer and the independent oracle writer. Schemas: `editor-contracts/2.15.0/template-change.schema.json`, `editor-contracts/2.15.0/object-application.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_template_changes_215.py` (`--check`). Cases: `cases.json`. Expected results: `oracle.json`, written separately. Earlier editor versions are not changed.

## 0. What this is and is not

- A **template change** compares two 2.14.0 object templates, the one in use (`from`) and a new one (`to`), member by member, and records what kind of change each member has and what the change requires before anyone may use it. Tyr recomputes the classification; the document must state exactly what Tyr computes.
- An **object application** binds one 2.14.0 template, pinned by digest, to one equipment: its `identity` and `calibration` bindings, the record key it selects, and the PLC address of each slot (an opaque string). A new template revision never reaches an existing application: an application is evaluated only with the template it pins.
- Both are **editor** documents. No intake or wire entry takes them, nothing adopts or submits them, no URI lifecycle event is written and no device or database is read.
- A classification is what Tyr can compute from the documents. It is not a proof that a change keeps a meaning, and it says nothing about the product. "Equivalent" below means equal outputs on every input combination Tyr enumerates, nothing more.

## 1. The template change document

`kind` `template-change`, `contractVersion` `2.15.0`, `id`, `version`, `body`, `digest`.

`body`:

| Field | Meaning |
| --- | --- |
| `from`, `to` | pins of two 2.14.0 object templates (`{kind, contractVersion, id, version, digest}`) |
| `rename` | `{<name in from>: <name in to>}`: slot, field, constant, condition, rule input and rule node names, 0 to 64 entries |
| `declared` | `{<member>: "kept" | "changed"}`: the reviewer's view of each member's business meaning; every member of `from` exactly once |
| `members` | the classification, one entry per member of `from` in member order (section 3) |

## 2. The object application document

`kind` `object-application`, `contractVersion` `2.15.0`, `id`, `version`, `body`, `digest`.

`body`: `template` (pin of a 2.14.0 object template), `equipment` (free text), `bindings` (`{<constant>: <value>}`, the record context's `identity` and `calibration` constants, each exactly once), `key` (`{<select field>: <string>}`), `addresses` (`{<slot>: <address string>}`, every slot of the template exactly once).

Evaluating an application with a case (`evaluatedAt`, `slots`, `result`, `declarations`, `meaning`) is the 2.14.0 evaluation of its pinned template on the case whose record part takes `result` and `declarations` from the case and `key` and `bindings` from the application. The pinned template is used even when a newer revision of it is among the parts.

## 3. Classifying one member

`from` and `to` must have the same member names in the same order; otherwise the change is refused (`change.members-differ`, section 4). For each member, Tyr computes from `from` (renamed by `rename`) and `to`:

1. **Signature**: the member's `type` and `unit`.
2. **URI**: the member's `semanticId`.
3. **Business footprint**, by derivation:
   - `constant`: the constant's role and type, and for a `business-rule` constant its value.
   - `record-field`: the field's type and nullability.
   - `difference`: the minuend slot's type and scope, the subtrahend field's type.
   - `condition`: the rule's output type and its **table**: the rule's value for every combination of its inputs, when every input is `Boolean` and there are at most 8 inputs (inputs in name order after renaming, `false` before `true`, each combination evaluated with all inputs valid and at one time). A rule with another input type has no table; its footprint is the rule body after renaming.
   - for every member whose derivation reads the record context: the context's select fields and scope requirements (renamed; statements dropped).
   - the derivation kind (`from`).
4. **Expression**: the member's derivation, the pinned record context body (for a member that reads the record), the rule body and the condition's input mapping (for a `condition`), the minuend slot's name, type and scope (for a `difference`) and the frame, all after renaming, free text dropped (as in 2.14.0 `same_definition`).
5. **Names**: the member's derivation (the slot, field, constant or condition it names) and, for a `condition`, its input mapping, without renaming.

The member's `change` is the first that holds:

| `change` | When | `requires` |
| --- | --- | --- |
| `new-meaning` | the URI differs | `["impact-review", "new-uri"]` |
| `meaning-change` | same URI, and the signature or the business footprint differs | `["impact-review", "new-uri"]` |
| `rule-change` | same URI, signature and footprint, and the expression differs | `["new-template-pin", "virtual-test"]` |
| `address` | same expression, and the names differ | `["new-application-pin", "virtual-test"]` |
| `unchanged` | otherwise | `[]` |

An entry of `members` is `{member, change, requires, equivalence}`. For a member that is a `condition` on both sides, `equivalence` is `table` when both rules have a table and the tables are equal, `null` when both have a table and the tables differ, and `not-computed` when either rule has no table. For every other member it is `null`. `table` means equal outputs on the enumerated valid inputs only: evaluation order (`lazy` or `eager`), time and quality handling are not part of it, which is why such a member is still a `rule-change`.

## 4. The check of a template change, in this order (the first failing step gives one code)

1. The document on its own: `contract.not-an-object`, `contract.kind-unknown`, `contract.version-unsupported`, `jcs.non-integer-number`, `contract.schema`, `digest.mismatch`, as for every editor document.
2. Pins: `from`, then `to`. A pinned template not among the parts, or whose kind, contract version, id, version or digest differs from the pin: `change.pin-mismatch`. Each template must then pass the 2.14.0 check (its code is returned as is). The same id and version on both sides: `change.same-template`. Different ids: `change.template-id-differs` (a change is a revision of one template).
3. Members: different member names or order: `change.members-differ`. `declared` not naming every member exactly once: `change.declared-mismatch`.
4. Classification: `members` not equal to what Tyr computes: `change.classification-mismatch`.
5. **URI overwrite**, for each member in order: its `change` is `meaning-change` (its business meaning changed under the same URI), or it is declared `changed` and its `change` is `rule-change`, `address` or `unchanged` (the reviewer says the meaning changed but the URI is kept): `change.uri-overwrite`.
6. **Declared kept**: a member declared `kept` whose `change` is `new-meaning`: `change.declared-mismatch`.

A change that passes gives `{"ok": true, "members": [{member, change, requires, equivalence}...], "requires": [<every distinct requirement, sorted>]}`.

## 5. The check of an application, and application revisions

`check_application(doc, parts)`:

1. The document on its own, as above.
2. The pinned template not among the parts or not matching its pin: `application.template-stale` (a template revision does not reach the application). The template must pass the 2.14.0 check.
3. `bindings` must name exactly the record context's `identity` and `calibration` constants, each of the constant's type (and a `calibration` value within its range): `application.binding-mismatch`. `key` must name exactly the select fields, each a non-empty string: `application.key-mismatch`. `addresses` must name exactly the template's slots: `application.address-mismatch`.

Passing gives `{"ok": true, "template": <template id>, "equipment": <equipment>}`.

`compare_applications(old, new, parts, change)` for two checked applications; `change` is a template change document or nothing. Different ids, or `new.version` not above `old.version` (versions compared as three numbers): `application.revision-order`. Then:

- an `identity` binding (of the record context of `old`'s template) that differs: `application.identity-moved` (an application never moves to another equipment; another equipment needs another application id);
- the template pin differs: `change` must be given with `from` equal to `old`'s pin and `to` equal to `new`'s, else `application.change-missing`; the change is then checked (section 4; a failure returns its code);
- otherwise the result is `{"ok": true, "requires": [...]}`, where an address or key change adds `["new-application-pin", "virtual-test"]` and a template change adds its own `requires` (distinct, sorted).

## 6. Fixtures

Templates in `templates/` (revisions of `syn-t215.mes` built on the C3a MES template, and one other template; all pass the 2.14.0 check) and `templates-invalid/` (a revision that fails it), pinned record contexts and rules in `parts/`, changes in `valid/` and `refused/`, applications in `applications/` and `applications-refused/`. The change cases follow `docs/CANONICAL-SEMANTICS-AND-GENERATION.md` section 6: a PLC address change (with and without `rename`), a rule written another way with the same table, eager evaluation, the alarm and run priority swapped, a counter scope change, a derivation kind change (from a difference to a reported field), new URIs, and the record context's age limit changed. `cases.json` lists `changes`, `applications`, `runs` (applications evaluated) and `compares` (application revisions).

## 7. Not here

URI lifecycle events and their wire form (P6, Bifrost); conversion plans and how a requirement is cleared (C4a); storage (C4b); a missing input replaced by 0 or an earlier value, which 2.8.0 and 2.14.0 cannot express.
