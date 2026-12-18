# Oracle notes: editor 2.11.0 generation contracts

`oracle.json` was written by a separate reviewer from RULES.md (2.11.0, 2.7.0, 2.4.0, 2.3.0), the fixtures in this folder and the published docs, without reading the checker, the generator or any engine result. The reviewer found the first failing step of each refused case by comparing it with its valid sibling, and applied the rules by hand for the valid cases.

## First comparison

14 of 14 cases matched the checker on the first comparison. Nothing was changed in the rules, the fixtures or the expectations after it.

## Points the reviewer had to interpret

- `contextStatus`: the semantic-context rules were outside what the reviewer read; from `docs/P4-F-CONTEXT-2.3.0.md` it took every context as `confirmed` (the period item is not needed for an instantaneous observation).
- `closure`: taken as `complete` from `docs/P4-F-CLOSURE.md` (the only leaf is the PLC connection node, which has an asserted address claim, and nothing is unresolved).
- Blocker order: `representation:<status>` after the static-fit blockers and before `interpretation-loss`; `scale-value-not-compared` after it (2.7.0 step 13).
- `recipe-a` and `recipe-b`: no after-read node, since the source reads the endpoint itself (2.4.0 zones).
- `recipe-a-reads-plc`: the node-kind check comes before the address-claim check (2.11.0 step 7).
- The count's output type fact rests on a decision although the count node's type claim says `UInt32`: a decision basis is allowed (2.4.0 step 8).
- Digests and wire pins were not recomputed by the reviewer.
