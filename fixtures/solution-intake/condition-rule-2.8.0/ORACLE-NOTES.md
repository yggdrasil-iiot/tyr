# Oracle notes: editor 2.8.0 condition rules

`oracle.json` was written by a separate reviewer from `RULES.md`, `cases.json`, the fixture documents and the two schemas, without reading `backend/`, `scripts/` or `frontend/`. The reviewer computed digests with a standalone snippet that imports nothing from the repository.

## First comparison

- Evaluations: 31 of 31 matched.
- Checks: 27 of 29 matched. The two others were fixture faults, not rule or checker faults: `refused/logic-type.json` and `refused/when-type.json` each held a second, earlier violation (the change left a node unused, so step 5 refused them as `condition.node-unused` before step 7). The reviewer named `when-type` as unclear for that reason. Both variants were rewritten in the generator so that each holds exactly one violation; the reviewer re-read them and answered `condition.logic-type` and `condition.when-type`, which the checker gives.

## Points the reviewer named as unclear

- Whether E is checked as soon as it is set to `required` (case `frame-alarm-running-bad`). The reviewer assumed yes; so does the implementation. RULES.md section 3 now says so in words. No expected result changed.
- Refused documents that reuse the lazy rule's digest (`version-unsupported`, `non-integer-number`): earlier steps decide first, as the rules say. No change.
- `selector-op`, `state-previous-value` and `too-many-branches` are refused by the schema. No change.
