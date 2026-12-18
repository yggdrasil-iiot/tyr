# Editor 2.8.0 condition rules: a bounded, stateless condition (P4-F stage C, C1a)

Status: rules for the implementer and the independent oracle writer. Schema: `editor-contracts/2.8.0/condition-rule.schema.json` (shared definitions from `editor-contracts/2.3.0/common.schema.json`). Generator: `scripts/generate_condition_rules_28.py` (`--check`). Cases: `cases.json`. Expected results: `oracle.json`, written separately.

## 0. What this is and is not

- A condition rule states how one output value is chosen from typed inputs: comparisons, `not`/`and`/`or`, and an ordered list of branches with a required `otherwise`. It is an **editor** document. Tyr evaluates it only in its own virtual preview. It is not a wire document, Bifrost does not read it, and nothing here adopts or submits anything. A plan that needs a condition rule stays blocked as not representable in the wire contracts.
- It has no state: no previous value, no counter base, no reset, no window, no timer, no product script. A document that asks for one fails the schema (there is no such operation).
- It does not replace `bounded-selector` (wire value graph). That operation picks one of finite candidates by an integer index; a condition rule is not lowered to it, and the selector keeps its meaning.
- A failing input is never replaced by a default, `false`, `0` or the previous value. The result is then `blocked`.

## 1. The document

`kind` `condition-rule`, `contractVersion` `2.8.0`, `id`, `version`, `body`, `digest`, optional `envelope`. `digest` is the SHA-256 of the RFC 8785 form of the document without `digest` and `envelope` (as for every editor document). Numbers are integers only; a `Double` value is a decimal string.

`body`:

| Field | Meaning |
| --- | --- |
| `inputs` | 1 to 16 typed inputs `{name, type}`; `type` is `Boolean`, `Int32`, `Double` or `String` |
| `output` | `{type}`, the type of the chosen value |
| `evaluation` | `lazy` or `eager` (section 3) |
| `required` | input names that must be valid whatever branch is chosen (for example inputs a common frame requires); may be empty |
| `time` | `maxAgeMs` (1 to 86400000) and `maxSkewMs` (0 to 86400000) |
| `nodes` | 1 to 64 expression nodes, each with a unique `id` |
| `branches` | 1 to 8 `{when, then}` pairs, in priority order: the first `when` that is true wins |
| `otherwise` | the node chosen when no `when` is true |

Nodes (`op`):

| `op` | Fields | Type of the node |
| --- | --- | --- |
| `input` | `input`: an input name | the input's type |
| `const` | `type`, `value` | `type` |
| `compare` | `operator` (`eq`, `ne`, `lt`, `le`, `gt`, `ge`), `left`, `right`: node ids | `Boolean` |
| `not` | `arg`: node id | `Boolean` |
| `and`, `or` | `args`: 2 to 8 node ids | `Boolean` |

`when`, `then`, `otherwise`, `arg`, `args`, `left` and `right` name nodes by `id`.

Value forms (for a `const` value and for an input sample value):

| Type | Form |
| --- | --- |
| `Boolean` | JSON `true` or `false` |
| `Int32` | JSON integer from -2147483648 to 2147483647 |
| `Double` | string matching `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$`, read as an exact decimal |
| `String` | JSON string of 0 to 200 characters |

## 2. The check, in this order (the first failing step gives the result)

Each refused fixture holds exactly one violation.

1. **The document on its own.** Not an object: `contract.not-an-object`. `kind` not `condition-rule`: `contract.kind-unknown`. `contractVersion` not `2.8.0`: `contract.version-unsupported`. A non-integer JSON number anywhere: `jcs.non-integer-number` (an integer beyond 2^53-1: `jcs.unsafe-integer`). Schema: `contract.schema`. Digest: `digest.mismatch`.
2. **Names.** Two inputs with the same name: `condition.input-duplicate`. Two nodes with the same id: `condition.node-duplicate`. A `required` name that is not an input: `condition.required-unknown`.
3. **References.** An `input` node naming an undeclared input, or any node id (in `arg`, `args`, `left`, `right`, `when`, `then`, `otherwise`) that no node has: `condition.reference-unknown`.
4. **Cycles.** A node that depends on itself through `arg`, `args`, `left` or `right`: `condition.cycle`.
5. **Use.** A node not reachable from any `when`, `then` or `otherwise`: `condition.node-unused`. An input that no `input` node reads and that is not in `required`: `condition.input-unused`.
6. **Depth.** Depth of a node: 1 for `input` and `const`; otherwise 1 plus the largest depth of its operands. A `when`, `then` or `otherwise` node deeper than 8: `condition.too-deep`.
7. **Types.** A `const` value not in the form of its `type` (section 1): `condition.const-type`. A `compare` whose two operands differ in type: `condition.compare-types`. `lt`, `le`, `gt` or `ge` on `Boolean` or `String` operands: `condition.compare-operator`. A `not`, `and` or `or` operand that is not `Boolean`: `condition.logic-type`. A `when` node that is not `Boolean`: `condition.when-type`. A `then` or `otherwise` node whose type is not `output.type`: `condition.output-type`.

A document that passes is reported as `{"ok": true, "inputs": [sorted input names], "nodes": <node count>, "depth": <largest depth among when, then and otherwise nodes>, "branches": <branch count>}`.

## 3. Evaluating one case

A case gives `evaluatedAt` (timestamp) and `inputs`: an object from input name to `{value, quality, observedAt}`, `quality` `good` or `bad`. A declared input absent from `inputs` is missing. A name in `inputs` that the rule does not declare refuses the case: `case.input-unknown` (nothing is evaluated).

**Validity of one input** (the first that applies): absent: `input-missing:<name>`; value not in the form of the input's type: `input-type:<name>`; `quality` `bad`: `input-bad:<name>`; `observedAt` after `evaluatedAt`: `input-future:<name>`; `evaluatedAt` minus `observedAt` greater than `maxAgeMs` (in milliseconds): `input-stale:<name>`. Otherwise valid.

**Inputs of a node**: the inputs its `input` nodes read, through all operands.

**The evaluated set E**, built in steps; when E is first set and after each addition, if any input in E is invalid, the result is `blocked` and E stays as it is (so an invalid `required` input blocks before any `when` is read).

- `eager`: E is every declared input. Then each `when` is computed in order; the first true one gives the branch, else `otherwise`.
- `lazy`: E starts as `required`. For each branch in order: add the inputs of its `when`; compute the `when`; if true, add the inputs of its `then` and stop with that branch. If no `when` is true, add the inputs of `otherwise` and choose `otherwise`. A `then` of a branch not chosen is never computed, so its inputs are not checked.

If no input of E is invalid: when E has two or more inputs and the latest `observedAt` minus the earliest exceeds `maxSkewMs`, the result is `blocked` with `skew-exceeded`.

**Computing nodes** (only on valid inputs): `compare` on `Int32` and `Double` compares numbers exactly (a `Double` as an exact decimal, so `"80.0"` equals `"80"`); on `String` and `Boolean` only `eq` and `ne` exist and compare values exactly. `not`, `and`, `or` are the Boolean operations over all their operands. `input` gives the sample value; `const` gives its value.

**Result**:

- value: `{"status": "value", "value": <value of the chosen node>, "type": <output.type>, "branch": <0-based index of the chosen branch, or "otherwise">, "evaluated": [sorted E], "reasons": []}`. A `Double` value is the decimal string as given (the sample's string, or the const's string).
- blocked: `{"status": "blocked", "value": null, "type": <output.type>, "branch": null, "evaluated": [sorted E], "reasons": [sorted: the reason of every invalid input in E, or "skew-exceeded"]}`.
- refused case: `{"status": "refused", "code": "case.input-unknown"}`.

## 4. Fixtures

- `valid/*.json`: six rules.
  - `op-state-lazy`: inputs `alarmActive`, `running` (Boolean); Int32 output; alarm first (2), then running (1), otherwise 0; lazy; nothing required.
  - `op-state-eager`: the same with `eager`.
  - `op-state-frame`: the same as lazy, with `running` required.
  - `threshold`: `temperature`, `limit` (Double), `mode` (String); String output `HIGH` when temperature > limit and mode is `auto`, otherwise `NORMAL`.
  - `count-band`: `count` (Int32); -1 when count < 0, the count itself when count <= 100, otherwise 100.
  - `not-or`: `a`, `b` (Boolean); Boolean output true when (not a) or b, otherwise false.
- `refused/*.json`: one violation each (file name says which). Two of them are the stage-C boundaries in schema form: `refused/state-previous-value.json` asks for a previous value and `refused/selector-op.json` uses the wire `bounded-selector` operation; there is no such node, so both fail the schema.
- `cases.json`: `checks` (each document file, expected by the oracle as the check result) and `evaluations` (a valid rule, a case, expected as the evaluation result). All rules use `maxAgeMs` 1000 and `maxSkewMs` 500.

## 5. Not here

How a condition rule joins a generation contract, record selection, constants and a whole object (C1b, C3a); running it inside a conversion plan; any wire form or Bifrost check (stage D decides); vendor expressions; state.
