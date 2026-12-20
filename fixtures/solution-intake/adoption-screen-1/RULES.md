# P4-F D4b: conversion and adoption on the screen

Rules for the section that D4b adds below the interpretation chain (frontend/interpretations.js) and for the isolated
browser acceptance of the direct screen path (scripts/adoption-screen/accept.py). Scenarios: the two synthetic D1a
scenarios `g23-temp` and `g211-recipe-a` (fixtures/solution-intake/interpretation-evidence-2.29.0/valid).

## 0. Scope

- The chain stays read only (C5b, fixtures/solution-intake/chain-1/RULES.md). The new section has its own element
  (`#it-act`) after the chain; the chain's own controls are unchanged.
- The section writes only when a person presses one of its buttons. Each button sends one request to a route that
  already exists; D4b adds no route and changes no server code.
- An adoption is not an approval. A submission is exported on the submission screen, as before. Signed approval and
  publication stay with Bifrost's command line.

## 1. What the section shows

It reads the chain's JSON form (`PUT /api/interpretations-chain`, `format` `json`) for the open snapshot and shows, for
each stored generation contract: its pin, endpoint, integrity and check, a form to create a conversion plan, and the
stored plans with status (`candidate` or `blocked`) and blockers. A plan has an adopt button only when its status is
`candidate` and its integrity and check are `ok`. Every value is escaped.

## 2. Writes

| Button | Route | Request |
|---|---|---|
| Upload, kind review decision | `PUT /api/interpretations-decision` | sidecar id, sidecar revision, a new key, the open snapshot digest, the file in base64 |
| Upload, kind editor document | `PUT /api/interpretations-editor` | sidecar id, sidecar revision, a new key, the file and the chosen wire files in base64 |
| Create conversion plan | `PUT /api/interpretations-plan` | sidecar id, sidecar revision, a new key, plan id, the contract's pin, the chosen run's pin or null |
| Adopt | `PUT /api/interpretations-adopt` | a new key, the workspace revision and SHA-256 from `GET /api/scenarios`, the plan's pin (D3a-2) |

After a sidecar write the screen reads the sidecar status and the chain again. After an adoption it reads the
workspace again (the revision badge shows the new revision) and shows the record's generated documents, key, revision
and receipt SHA-256. "Open on the submission screen" switches to the submission screen with the adopted mapping set
selected; nothing is exported until the person submits that form. A refusal shows its code and message and changes
nothing on the screen.

## 3. The direct screen path (acceptance)

For each scenario, on a fresh workspace database holding the scenario's workspace before adoption (D3a-2 RULES.md
section 5 step 2), inside `docker run --network none` with Bifrost's gates jar (2.29.0 support) as the server's
receiver:

1. Source material: start the sidecar and import the snapshot, bundle and profile files with the import form.
2. Issues: open the set and its review report. Upload the scenario's review decision documents, in order, with the
   upload form. Then, where an issue is open (`g23-temp`), record a `hold` decision on the first open issue with the
   judge form; that issue lies outside the closure the plan pins. Review decisions form a chain, so the judge-form
   decision comes after the uploaded ones: recorded first, it would break the uploaded chain
   (`editor.chain-broken`).
3. Conversion: upload the semantic context with the wire documents it names, the generation contract and the virtual
   run; create a conversion plan for the one contract with that run. It must show as `candidate`.
4. Review and adoption: adopt it. The workspace gains exactly one revision and one adoption record for that plan.
5. Submission: open the adopted mapping set on the submission screen (it must be the only one selected), export it,
   and ask Bifrost to check it from the screen. The proposal is `2.29.0` with the manifest, Tyr's preflight finds
   nothing, and Bifrost accepts it. Approve with two keys and publish with Bifrost's command line, then refresh on the
   screen: it shows the release. The published payload carries the 2.29.0 manifest and the exported proposal bytes.

Also recorded: loopback-only network, Python and browser connections outside it refused, no script error, no content
security policy violation, every browser request to the server's own origin, and the set of non-GET API calls.

## 4. Limits

- The generation contract pins the review decision documents by id. A decision recorded with the judge form gets a new
  id, so a contract written before it cannot cite it; the path uploads the decision documents the contract cites.
- The fixtures are synthetic. Bifrost's acceptance is not product support.
