# Notes on the explore-1 oracle

- The reviewer computed two closures itself from `docs/P4-F-CLOSURE.md`: `n.c-out` (the write edge into it is not
  followed) and `n.k-d2-speed`; `n.line1-tempavg` of the Mimir pio-like set was computed for the added case
  `mimir-pio-tempavg`. The other closures come from `closure-1.1.0/oracle.json` and from the closure the assessments
  declare.
- `mimir-pio-tempavg` was added after the first comparison, when fault injection showed that no case had an
  unresolved item touching a closure only through `affectedNodeIds`. The same reviewer wrote its expectations under
  the same restrictions; the other twelve cases were not changed.
- Readings the reviewer stated: tampering with the first decision makes `review` damaged while `integrity` stays ok;
  a missing `access`, `targetNodeId` or `locator` is given as `null`; reasons are sorted by code.
- Not exercised by any case: an item touching a closure only through its edge, and a node held by two `contains`
  edges.
