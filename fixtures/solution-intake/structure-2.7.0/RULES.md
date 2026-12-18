# SI04 under the editor 2.7.0 rules: words, array elements and objects at scattered addresses (P4-F stage A)

Status: cases for the independent oracle writer. Generator: `scripts/generate_structure_27.py` (`--check`). Every case is a generation contract judged exactly by `fixtures/solution-intake/generation-contract-2.7.0/RULES.md`; this folder adds no rule, no code and no refusal code. It shows what stage A keeps for SI04 (structure, order, range and each input's evidence) and where it stops.

## 0. The snapshot set

`synthetic-chain-like` showed one word-combining step; this Tyr-written 1.1.0 set, `synthetic-structure-like` (folder `set/`), has three structures. Each case uses `set/`, `decisions.json`, `wire/manifest.json` and the context it names in `cases.json`.

- **Words**: `Press1.Total.Low` and `Press1.Total.High` are two registers with an address and a word role (`low`, `high`); the operation `Press1.Total#combine` joins them (inputs named `low` and `high`, a word order `high-first`); `Press1.Total` is the joined value.
- **Array**: `Press1.Slots` has an address, a lower bound `1` and a length `4`; `Press1.Slots[2]` refers to it and states the index `2`.
- **Object**: `Press1.Recipe.A` and `Press1.Recipe.B` sit at addresses `41001` and `45001`. The semantic definition has a `Structure` member `recipe` with leaves `a` and `b`, and a `StructureArray` member `slots` (shape `[4]`, lower bounds `[1]`) with leaf `value`.

Word role, word order, lower bound, length and index are not fixed claim fields, so each is accounted with the role `structure` and a confirming decision that targets the claim (2.7.0 step 6).

## 1. What the cases show

- **Read as the product publishes it** (`total`, `slot-2`, `recipe-a`, `recipe-b`): the structure claims stay in the claim accounts, one by one, with every address; the product computes the structure before the read, so it gives no reason and the value is representable.
- **Word decoding and array elements in the graph** (`total-decode`, `slot-2-element`): the ops `decode-u32-words` and `array-element` are outside the 2.4.0 op list (`editor.graph-op-unsupported`). A typed `solution-tag` source can only be `Int32`, `Double`, `Boolean` or `String` (wire `source-definition` 2.7.0), so it cannot give the raw 16-bit words or the array that these ops take; this is the reason 2.4.0 gives for leaving them out.
- **An imitation of the join** (`total-imitation`): both words read raw and joined as high times 65536 plus low (`linear`, then `add`). The combining step states a word order that no allowed op carries, so it is left `not-represented` and the value is unsupported; declaring it carried by the graph is refused (`total-combine-represented`, `editor.node-account-invalid`), and so is declaring no loss (`total-imitation-loss-none`).
- **Every input keeps its evidence**: leaving out the low word's address claim is refused (`total-low-address-unaccounted`, `editor.claim-accounts-mismatch`); a word role without a decision is refused (`total-word-role-undecided`, `editor.claim-role-invalid`).
- **An object is one contract per member**: `recipe-a` and `recipe-b` each pin their own member path and read their own address; a contract whose member path does not match its context is refused (`recipe-a-as-b`).

## 2. Known limits

- No structure is assembled: Tyr does not decode words, select elements or build objects. Whether an imitation gives the product's value, and boundary values (word overflow, an index outside the bounds), are virtual-equivalence questions (stage C).
- The order and role of graph inputs (which input is high, which is low) are not checked against the word-role claims.
- A structure claim on an input node (the word role of a register read raw) gives no reason: 2.7.0 step 8 looks only at structure nodes after the read, where the join happens.
- No contract covers a whole object or array at once; each member or element is its own contract.
- Fixtures are synthetic and imply no product support.
