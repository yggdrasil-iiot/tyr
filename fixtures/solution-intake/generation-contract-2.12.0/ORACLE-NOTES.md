# Oracle notes: editor 2.12.0 generation contracts

`oracle.json` was written by a separate reviewer from RULES.md (2.12.0, 2.11.0, 2.7.0, 2.4.0, 2.3.0), the fixtures in this folder and the published docs, without reading the checker, the generator or any engine result. The reviewer found the first failing step of each refused case by comparing it with its valid sibling, and applied the rules by hand for the valid cases.

## First comparison

10 of 10 cases matched the checker on the first comparison. Nothing was changed in the fixtures or the expectations after it. One sentence of RULES.md was made clearer afterwards (where the policy check sits in the order, point below); it changes no result.

## Points the reviewer had to interpret

- `structure.selectors` in the result: read as a count, like `words` and `arrayElements`.
- Representation reasons: plain strings, the out-of-range reason first, for both out-of-range policies; their severity makes the status `conditional`.
- Where the policy check sits: the first text could be read as placing it after step 9. It did not matter here, since `select-policy-not-referenced` fails no other step. RULES.md now says it keeps its place inside 2.11.0 step 7.
- The `outOfRange` field of the selection policy is held by the first selector node, not by a mapping field, so there is no `editor.policy-reference-missing`.
- `select-previous-index`: the wire schema accepts a `previousIndex` input, and the index source used twice is one pinned source, so the refusal comes at step 8.
- `select-declared-default` and `select-index-from-candidate`: plain declaration mismatches at step 9; the decision texts are never read, and there is no separate rule for an index that is also a candidate.
- `select-wide-candidate` and `select-index-with-unit`: their value facts rest on reviewer decisions and pass, so the refusals come at step 8; inside a selector node the order is index type, candidate type, candidate unit, default range.
- Wire digests and schema validity were not recomputed; taken as consistent with the pins.
