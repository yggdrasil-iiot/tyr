# Notes on the review-1 oracle

- First comparison: 2 of 9 cases matched. The other 7 differed in one place only: the implementation added the code
  `unresolved` to an issue that was already a reason `unresolved-issue`, while RULES.md section 2 gives `unresolved`
  only to a touching item that is not also a reason. The oracle followed the rule; the implementation was fixed and
  all 9 cases match. The oracle was not changed.
- The reviewer computed its own closures for the Kepware-like tags and two closure-d endpoints with a calculator it
  checked against `closure-1.1.0/oracle.json`, `closure-boundaries/oracle.json` and `explore-1/oracle.json`.
- Readings the reviewer stated: decision digests are masked as `#1`, `#2`, ... in chain order; a refused stale request
  stores no key; an extra request key is refused before the key and revision checks.
- Not exercised by any case: a touching unresolved item that is not also a closure reason (in every fixture each
  touching item is also an `unresolved-issue` reason), so the code `unresolved` never appears in an expected reply.
