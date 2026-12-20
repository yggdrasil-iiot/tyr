# Wire 2.29.0 interpretation evidence: the manifest, the clean scenarios and Tyr's preflight (P4-F stage D, D1a)

Status: rules for the implementer and the independent oracle writer. Schemas: `contracts/2.29.0/interpretation-evidence.schema.json`, `contracts/2.29.0/mapping-proposal.schema.json` (shared definitions from `contracts/2.29.0/common.schema.json`). Generator: `scripts/generate_interpretation_evidence_229.py` (`--check`). Cases: `cases.json`. Expected results: `oracle.json`, written separately. Wire 2.28.0 (D0) and every editor contract stay as they are.

## 0. What this is and is not

- **2.29.0 is a proposed wire version.** It carries one stage C candidate (a 2.16.0 conversion plan with status `candidate`) to Bifrost with everything Bifrost needs to check it on its own. Bifrost does not accept 2.29.0 yet (stage D, D2a and D2b); until it does, it refuses a 2.29.0 proposal, and Tyr exports none (adoption and submission stay locked until D3a and D3b).
- **Supported subjects are a closed set**: a 2.3.0 generation contract with assembly shape `mapping`, and a 2.11.0 generation contract with assembly shape `source`. These are the two subjects that reach `candidate` in the merged 2.16.0 fixtures. Every other generation-contract version, every other shape, an object template, a condition rule and a record context is refused (`evidence.subject-unsupported`).
- **One endpoint per manifest.** The submission scope is the endpoint's closure: unresolved items outside the closure are listed in `exclusions` and excluded; nothing else is excluded. Several endpoints in one proposal are out of scope for stage D.
- **Synthetic profiles only.** The two scenarios read synthetic Mimir sets (`synthetic-pio-like`, `synthetic-structure-raw`). `mimir.profileClass` is `synthetic`: a PASS is never product support. Their snapshots name input artifacts whose bytes do not exist, so no input bytes travel (section 3).
- **Four statuses stay apart** (MG08): business fit, virtual test, signed approval and runtime confirmation. The manifest never states an approval: `signedApproval` is always `not-requested` and `runtimeConfirmation` always `unknown`.
- **Tyr's preflight is not a receiving check.** It keeps Tyr from exporting a dangling or inconsistent manifest (section 6). Judging the content (closure, decision chain, plan recheck, correspondence to the wire mapping) is Bifrost's, in its own code.

## 1. The clean scenarios

A merged stage C fixture folder holds deliberately broken wire documents next to good ones, so it is not a submittable package. Each scenario builds a clean wire set from one merged folder, then rebuilds every document that pins it with the merged code, and requires the same outcome as the merged plan.

| Scenario | Merged plan | Subject | Run | Wire set kept |
| --- | --- | --- | --- | --- |
| `g23-temp` | `conversion-plan-2.16.0/valid/g23-temp-run.json` | `generation-contract-2.3.0` case `temp` | `virtual-run-2.10.0/valid/g23-temp.json` | the semantic definition, the target instance, the mapping set with only the mappings `temp`, `speed`, `mode`, `reset`, and the four sources they read |
| `g211-recipe-a` | `conversion-plan-2.16.0/valid/g211-recipe-a-run.json` | `generation-contract-2.11.0` case `recipe-a` | `virtual-run-2.13.0/valid/g211-recipe-a.json` | the semantic definition, the target instance, the mapping set with only the mappings `count`, `temp`, `a`, `b`, `e2` plus three new mappings `e1`, `e3`, `e4`, the graphs and sources these read, and three new graphs `syn-g211-element-1`, `-3`, `-4` (the array `slots` has shape 4 and lower bound 1) |

The new element graphs are copies of `syn-g211-element` (`graph-element.json`) with the id `syn-g211-element-<i>` and the index of its `array-element` node set to `<i>`; the new mappings are copies of `e2` with the mapping id `e<i>`, the graph reference changed, and the member path index `<i>`. Without them the array `slots` is incomplete and Tyr's package check refuses the set (`mapping.incomplete-object`).

Rebuilding, in this order, each document stamped again (`digest`, RFC 8785) after its change:

1. The mapping set: the kept mappings in their merged order, the new ones after them in index order.
2. The generation contract: `assembly` wire pins (`sha256` of the written bytes, section 7) set to the clean documents; nothing else changes.
3. The virtual run: the merged run's own cases and expected values, run again with the merged `build` of its version on the rebuilt contract and the clean wire set. Its id is the merged id with `.d1a` appended.
4. The conversion plan: the merged 2.16.0 `build` with the id `synthetic/d1a/plan-<scenario>`.

The scenario is valid only if: the contract's merged check gives no refusal; the run's status is `passed-in-scope` with every case matched; the plan's status is `candidate`; and Tyr's package check (`scripts/p3a_contracts.py validate_package`) gives no error for the bundle. The generator fails otherwise. The snapshot, bundle, profile, semantic context and review decisions are the merged ones, unchanged.

## 2. The workspace and the adoption record

Written next to the bundle as `valid/<scenario>.workspace.json`; it is not part of the proposal.

The fixtures stand for the state right after an explicit adoption (D3a). The workspace is a Tyr workspace 2.0 holding exactly the clean wire set: `equipment` one row per `equipmentInstanceId` used (label `<id> (synthetic D1a fixture)`), `connections` empty, `sources` one row per source definition (`definition`, `label` its id, `note` `synthetic D1a fixture`, `origin` `synthetic`, `capturedAt` `2026-12-19T00:00:00Z`), `semantics`, `targets`, `graphs` and `mappings` the clean documents, each list in (id, version) order. Its revision is 2 (an empty store migrated to 2.0 at revision 1, then this workspace saved).

`adoption` in the manifest: `{"workspaceRevision": 2, "workspaceSha256": <Tyr's workspace digest (sample_quality.digest) of that workspace>, "idempotencyKey": "d1a-<scenario>"}`. Bifrost cannot recompute the workspace SHA-256 (it is Tyr's), so it is a record link, not a check.

## 3. The manifest

`kind` `interpretation-evidence`, `schemaVersion` `2.29.0`, `id` `interp-d1a-<scenario>`, `version` `1.0.0`, and:

| Field | Value |
| --- | --- |
| `mimir` | `{contractVersion: "1.1.0", profileClass: "synthetic", snapshot, bundle, profile}`, each a document pin (below) |
| `inputManifest` | `{entries, bytesCarried: false}`: `entries` the snapshot's `body.inputManifest`, copied |
| `endpoint` | the contract's `endpoint`, copied |
| `closure` | the contract's `closure`, copied |
| `captureScope` | the contract's `captureScope` |
| `exclusions` | the contract's `exclusions`, copied |
| `scope` | `{"policy": "one-endpoint-closure"}` |
| `editor` | `{semanticContext, decisions, generationContract, virtualRun, conversionPlan}`, document pins; `decisions` one pin per review decision the contract's check was given, in the order given |
| `planInputs` | the rows of the plan's workspace SHA-256 (2.16.0 RULES section 4), each `{kind, id, version, sha256}`, sorted as that section sorts them; `sha256` is the document's `digest` for a Mimir or editor document and the SHA-256 of the bytes for a wire document |
| `planBasis` | the plan's `basis`, copied |
| `status` | `{businessFit, virtualTest, signedApproval: "not-requested", runtimeConfirmation: "unknown"}`: `businessFit` the contract's `businessFit.status`, `virtualTest` the run's `status` |
| `equivalence` | `{engine, caseIds, notCovered, scope}`: the run's `engine`, its case ids in run order, its `notCovered`, and `scope` the fixed text `Tyr's virtual run of the listed cases on the clean wire set; not the product's value, timing or behaviour` |
| `unconfirmed` | section 4 |
| `targets` | the plan's `target`, copied |
| `adoption` | section 2 |

A **document pin** is `{evidence: {id, version: "1.0.0"}, sha256, document: {kind, contractVersion, id, version, digest}}`: `sha256` is the SHA-256 of the carried file's bytes; `document` names the document (`contractVersion` is `null` for the three Mimir documents, which carry `contractVersion` at the top level and name `1.1.0` through `mimir.contractVersion`).

Evidence ids: `interp-snapshot`, `interp-bundle`, `interp-profile`, `interp-semantic-context`, `interp-decision-<n>` (1-based, in `editor.decisions` order), `interp-generation-contract`, `interp-virtual-run`, `interp-conversion-plan`.

Media types: `application/vnd.yggdrasil.mimir.interpretation-snapshot+json`, `...mimir.source-bundle+json`, `...mimir.interpretation-profile+json`, `application/vnd.yggdrasil.tyr.semantic-context+json`, `...tyr.review-decision+json`, `...tyr.generation-contract+json`, `...tyr.virtual-run+json`, `...tyr.conversion-plan+json`.

## 4. Unconfirmed

`unconfirmed` lists, in this order:

1. When `captureScope` is not `declared-complete`: `capture scope is <captureScope>; no final-value equivalence is claimed`.
2. `no input bytes are carried: the Mimir set is synthetic`.
3. For each semantic-context member (in the context body's key order) whose value is an object with a `confirmation` member, and for each member of `validity` in its key order the same way: when `confirmation.status` is not `confirmed`, `semantic context <path> is <status>`, `<path>` being the member name, or `validity.<name>`.
4. For each entry `x` of the run's `notCovered`: `the virtual run does not cover <x>`.
5. `runtime operation is not confirmed`.

## 5. The bundle

`proposal.json`: `kind` `mapping-proposal`, `schemaVersion` `2.29.0`, `id` `p4f-d1a-<scenario>`, `version` `1.0.0`, `baseRelease` `null`, `files` the entries below in path order.

- Each clean wire document at `wire/<kind>/<id>.json`.
- Each evidence artifact a wire document cites (`evidenceRefs[].artifactId`, any depth): an evidence-artifact 1.1.0 `{id: <artifactId>, version "1.0.0", origin "synthetic", file {path "data/notes/<artifactId>.txt", sha256, mediaType "text/plain"}, capturedAt "2026-12-19T00:00:00Z", product null, scope [the equipment instance ids of the scenario, sorted]}` at `evidence/<artifactId>.json`, with the text file `synthetic D1a note for <artifactId>` plus a newline.
- Each carried interpretation file at `data/interp/<evidence id>.json` (its merged or rebuilt bytes), with its evidence-artifact (same fields; `file.mediaType` section 3) at `evidence/<evidence id>.json`.
- The manifest at `interpretation/0.json`.

## 6. Tyr's preflight

Tyr's package check (`scripts/p3a_contracts.py validate_package`) first reads every proposal entry in proposal order: a file whose bytes do not match its entry's SHA-256 gives `bundle.digest`, and a file its schema refuses gives `schema`, each with the file's bundle path, and a file the schema refuses takes no part in what follows. A document is checked against the schema of its own `schemaVersion` (a manifest that says `2.28.0` against the 2.28.0 schema, wherever it travels). It then checks a 2.29.0 proposal in this order; each failing check adds one error with the code shown and the path `interpretation-evidence:<manifest id>` (or `proposal.json` for the envelope):

1. **Envelope**: a 2.29.0 proposal carries exactly one manifest, of version 2.29.0; a 2.28.0 proposal applies the D0 preflight, which now gives the same code for a manifest that is not 2.28.0; a proposal before 2.28.0 cannot list a manifest at all (its schema refuses the kind, error `schema` on `proposal.json`, and nothing else is checked) (`interpretation-evidence.cardinality`, path `proposal.json`). The checks below stop at the first one that fails.
2. **Subject**: the manifest's `editor.generationContract.document.contractVersion` is `2.3.0` with the manifest's `targets.shape` `mapping`, or `2.11.0` with `targets.shape` `source` (`evidence.subject-unsupported`).
3. **Evidence**: every document pin names a present evidence-artifact 1.1.0 (same id and version) with an `interp-` id, the pinned raw SHA-256 and the role's media type, and the data file it names hashes to that SHA-256 (`interpretation-evidence.evidence`).
4. **Targets**: every wire pin in `targets` (sources, graphs, semantic definition, target instance, mapping set) is a proposal entry with the pinned SHA-256 (`interpretation-evidence.target`).
5. **Plan inputs**: every editor or Mimir document pin's `(kind, id, version, digest)`, except the conversion plan's own (a plan is not one of its inputs), is a row of `planInputs`, and every wire row of `planInputs` that names a document of the proposal has that entry's SHA-256 (`evidence.plan-inputs`).

The schema fixes the closed values (`profileClass`, `bytesCarried`, `scope.policy`, the four statuses, a non-null `planBasis.workspace`); a manifest the schema refuses gives the package error `schema` with the manifest's path and, since it then takes no part, the proposal is left without a manifest and step 1 adds `interpretation-evidence.cardinality`. A 2.28.0 manifest keeps the D0 preflight; that preflight now looks only at 2.28.0 manifests.

## 7. Bytes

A merged document the scenario does not change (the Mimir set, the semantic context, the kept wire documents) is copied byte for byte from its merged file. A document the scenario writes (the mapping set, a new graph, a review decision taken out of its list file, the rebuilt contract, run and plan, the workspace, the evidence artifacts, the manifest, the proposal) is written as Tyr writes documents: indent 2, UTF-8 without escaping, LF, one final newline. Digests are Tyr's own (`interpretation_intake.digest`, RFC 8785 without `digest`).

## 8. Cases

The two valid bundles are written under `valid/<scenario>/`. A refused case is not written out: `cases.json` gives, per case, the valid bundle it starts from and one change (`set` a JSON pointer in one file to a value, `remove` a pointer, `replace` a file by the bytes of a repository file, or `copy` a file to a new path with one `set`, the copy added as a proposal entry with the copied document's kind, id and version, entries kept in path order; after a `replace` the file's entry takes the new document's kind, id and version). After the change every proposal entry's SHA-256 is recomputed, so the only fault is the one named. `oracle.json` gives, per case, the result of the package check (`ok`, or the error codes in order), written separately.
