# Oracle notes: editor 2.10.0 virtual runs

`oracle.json` was written by a separate reviewer from `RULES.md`, `cases.json`, the stage-A contracts and their wire documents, the wire schemas under `contracts/` and the published `docs/`, without reading `backend/`, `scripts/` or `frontend/`, and without seeing the engine's results. The reviewer gave no issue `code` for any blocked case, because the documentation names none for these failures, so every blocked expectation is matched on the outcome alone.

## First comparison

30 cases in 11 runs. 27 matched. Three did not:

- `g23-mode` `zero`: the reviewer wrote the Int32 result as the JSON integer `0`; the engine gives the decimal string `"0"`. RULES.md section 2 did not say how an integer and a decimal string compare. It now says that two numbers, each a JSON integer or a decimal string, compare as exact decimals (a Boolean is not a number). The expected result was not changed; the case now matches.
- `g24-temp` `raw-215` and `raw-zero`: a real disagreement, kept as it is. The 2.4.0 wire graph `syn-calc-temp` declares one `linear` node (factor `0.1`) from the raw source `syn-c-temp-raw` (unit `1`) to unit `Cel`. The reviewer read that node literally and expected `21.5` and `0` Cel. The existing engine refuses a `linear` step whose output unit differs from its input unit (`graph.output-unit`) and gives no result. The wire schema accepts the graph and the stage-A checker passes the contract, so the stage-A fixtures, the wire graph schema and the engine do not agree on how a raw count becomes an engineering value. The run `g24-temp` is therefore `failed`. Which side should change is left to C2b, which covers scaling, and is not decided here.

## Points the reviewer named

- Ranges come from the semantic definitions (temperature -50 to 250, mode 0 to 1); out-of-range results are blocked (docs/P3-B-PREVIEW.md).
- Age and skew limits, bad quality and `uncertainInput` `reject` block, as docs/P3-D-TIME-QUALITY.md describes; a missing sample blocks under `missingInput` `reject`.
- A Boolean or a word as the value of a Double source gives no result; the documentation says input errors stop at the source stage but lists no such case.
- `g27-x-temp-int` `raw-215`: the reviewer expected a block because the mapping casts to Int32 onto a Double member. The engine also blocks, but earlier, for the same unit rule as `g24-temp` (the graph's `linear` step changes the unit). The case matches on the outcome only; the two reasons differ.
