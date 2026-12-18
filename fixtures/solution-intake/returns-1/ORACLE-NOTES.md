# Notes on the returns-1 oracle

- First comparison: 2 of 3 cases matched. In `closure-c` the oracle gave the judged reason as "The source was removed
  on purpose.", the reason of the similar decision in `../review-1/cases.json`, while this case's `cases.json` sends
  "Removed on purpose.". The oracle was corrected to the text the case sends (two places: the JSON decision and the
  HTML decisions row); nothing else differed and the implementation was not changed.
- The report parts were cross-checked by the reviewer against `../review-1/oracle.json`; the `nodes`, `edges` and
  HTML tables come from its own closures and the written rules.
- Readings the reviewer stated: an unresolved item without a locator gives `null` in JSON and `-` in HTML; a claim
  value cell is compact JSON (strings quoted); a proposed correction reads `device = "Dev2"`.
- Not exercised by the fixtures: an unresolved item with a locator and an `evaluation-cycle` issue in a returned file.
- The reply's `sha256` and the HTML line naming the JSON report's SHA-256 are checked by the tests against the bytes
  and against the JSON reply of the same state, not by the oracle.
