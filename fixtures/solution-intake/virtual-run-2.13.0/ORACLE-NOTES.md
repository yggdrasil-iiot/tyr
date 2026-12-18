# Oracle notes: editor 2.13.0 virtual runs

`oracle.json` was written by a separate reviewer from RULES.md (2.13.0 and 2.10.0), `cases.json`, the wire documents, the contracts and the published docs, by hand, without reading the engine, the generator, the checker or any run result.

## First comparison

The first comparison covered 28 cases in 9 runs (`g211-count/high-missing` was added later). 21 of 28 matched the engine: every case of the seven 2.11.0 runs, and none of the 7 selector cases. The 7 mismatches came from two points RULES.md did not state:

- The `selector` string in a selection. The reviewer used the node id (`force`); the engine reports `<graph id>/<node id>`. This affected the 5 value cases of `g212-select` and `g212-select-default`.
- Error codes after a graph node fails. The reviewer listed `selector.out-of-range` only; the engine also reports `mapping.input-invalid` for the mapping that reads the graph. This affected `g212-select/past-last` and `negative`.

RULES.md section 1 was then made explicit on both points, and the reviewer revised the affected entries from the new text alone (the revision lists each change and the sentence it follows from). No value, type, unit, loss or other code changed.

## One entry corrected from a published doc

`g211-count/high-missing` was added with the rule update. The reviewer gave `quality.missing-input` and marked it as a guess, since it found no doc naming the code. `docs/verification/P3-C-RESULTS.md` names the code for a missing sample as `sample.missing`, and the entry was set to that. This is the only entry not written by the reviewer.

## Points the reviewer had to interpret

- Doubles that are not exact in binary64 (0.3 and -3276.8) are written as the exact binary64 decimal expansion, worked out by hand; both match.
- The warning `selector.default-used` is not a loss, so `losses` stay empty for a default candidate.
- A bad-quality sample refused by the temporal policy gives only `quality.bad-input`.
- Values of `Int32` results are written as integers and those of `Double` results as decimal strings; the comparison reads both as exact decimals.
