# Interpretation chain report (P4-F stage C, C5a)

A read-only report, per stored snapshot set, of what the sidecar holds from the source interpretation to the conversion plan: the snapshot set, each generation contract about that snapshot, the semantic context it names, the virtual runs of the contract and the plans about it. Every value is taken from the stored documents or computed by the rules of `../sidecar-4/RULES.md` and `../sidecar-4-plans/RULES.md` (integrity and `check` as on a status read). The report never infers meaning from names, types, units or virtual values: the meaning shown is only what the semantic context records as confirmed, unknown or disputed. These rules are written before the implementation and are the only input of the expected results in `oracle.json`.

## 1. Request

`PUT /api/interpretations-chain` with `{"snapshotDigest": d, "format": "json" | "html" | "xlsx"}`. Read only: nothing is written and the revision does not change.

1. State `ready`, else 409 `sidecar.<state>`.
2. Exactly these two keys, `snapshotDigest` a string, `format` one of the three, else 422 `sidecar.request`.
3. A stored set whose snapshot digest is `d`, else 422 `sidecar.set-unknown`. A damaged set is still reported (section 2 shows its state).

The reply is `{"fileName": "interpretation-chain-<first 12 hex of d>-r<revision>.<format>", "mediaType", "sha256", "content"}` (`contentBase64` instead of `content` for xlsx, as in `../returns-2/RULES.md`). `sha256` is the SHA-256 of the file's bytes. Media types are those of the return API.

## 2. JSON report

UTF-8, keys sorted, indented by one space, ending in a newline. The same state gives the same bytes.

```
{"kind": "tyr-interpretation-chain", "formatVersion": "1.2.0",
 "snapshot": pin, "bundle": pin, "profile": pin,          (the set's pins: kind, id, version, digest)
 "set": {"integrity": "ok" | "damaged", "review": "ok" | "damaged"},
 "sidecarRevision": r,
 "scope": {"approval": "not-requested", "adoption": "explicit-one-candidate", "submission": "one-adoption-2.29.0", "virtualRuns": "in-scope-cases-only"},
 "contracts": [...], "damaged": [...]}
```

`contracts`: every stored generation contract whose recorded snapshot digest is `d`, in storing order:

```
{"contract": pin5, "integrity", "check",
 "endpoint": body.endpoint.nativeNodeId, "captureScope": body.captureScope, "closureNodes": body.closure.nodeIds,
 "businessFit": body.businessFit.status,
 "context": {"document": pin5, "integrity", "check", "chain": [pin5 of each earlier context, newest first], "fields": [...]} or null,
 "runs": [...], "plans": [...]}
```

- `set` holds the set's `integrity` and `review` exactly as a status read reports them (`../sidecar-2/RULES.md` section 4: the decisions are checked against the stored snapshot, so a damaged snapshot that has decisions gives `review` `damaged`).
- A pin5 is `{"kind", "contractVersion", "id", "version", "digest"}` as recorded for the stored row. `integrity` and `check` are those of the status read.
- A contract whose own bytes are damaged has `endpoint`, `captureScope`, `closureNodes` and `businessFit` `null` and `context` `null`; its `runs` and `plans` are still listed (they are matched by the pin5 recorded for the contract's row).
- `context` is the stored semantic context the contract's `semanticContextRef` names. When its bytes are damaged, `chain` is `[]` and `fields` is `[]`.
- `fields`: nine rows, in this order, each `{"field", "value", "status", "evidenceBasis", "reviewer"}` from the context body: `businessDefinition` (value: its `text`), `identityBasis` (its `text`), `workScope` (its `value`), `observation` (its `value`), `period` (its `value`, or `null` when there is none), `quantityCategory` (its `value`), `validity.absent` (its `value`), `validity.undefinedCode` (its `value`), `codeDictionary` (value: the number of entries). `status`, `evidenceBasis` and `reviewer` come from that fact's `confirmation`; an absent key is `null`.
- `runs`: every stored virtual run (bytes intact) whose `body.contract` equals the contract's pin5, in storing order: `{"run": pin5, "integrity", "check", "status": body.status, "cases": body.summary.cases, "matched": body.summary.matched, "mismatched": body.summary.mismatched}`.
- `plans`: every stored conversion plan (bytes intact) whose `body.subject` equals the contract's pin5, in storing order: `{"plan": pin5, "integrity", "check", "status": body.status, "blockers": body.blockers, "axes": {axis: body.axes[axis].status for the six axes}, "run": body.run or null}`. The values are those the plan recorded when it was made; `check` says whether they still hold (`plan.stale` when not).

`damaged`: every stored virtual run or conversion plan whose own bytes are damaged and whose recorded snapshot digest is `d`, in storing order, as `{"kind", "id", "version", "digest"}` from the stored row (it cannot be placed under a contract).

## 3. HTML document

One static page in the manner of `../returns-1/RULES.md` section 3: `<!DOCTYPE html>`, `lang="ko"`, one inline style, no script, nothing loaded, every text escaped. Title `해석 사슬 대조표 · <snapshot id>`; heading `해석 사슬 대조표`. Before the tables, three paragraphs:

1. `이 문서는 Tyr의 검토 기록이며 Bifrost 승인이 아니다. 가상 실행 통과는 사례 범위의 가상 시험이며 제품 동등성이 아니다. 의미 적합성은 의미 문맥의 확인 기록으로만 판단하고 이름·타입·단위·가상 수치의 일치로 정하지 않는다. 새 경로의 채택은 저장된 후보를 요청당 하나씩 명시해야 가능하며 제출은 채택 한 건의 문서를 2.29.0 제안으로 전달하고 Bifrost가 자체 코드로 검사한다.`
2. `snapshot <id> @ <version> · set 무결성 <integrity> · 검토 <review> · sidecar revision <r>`
3. `JSON 보고서 sha256 <hex>` (the SHA-256 of the JSON report of the same state).

Then one `<section id>` per table, each with an `<h2>` title and a table whose header cells and rows are:

- `pins` (고정 버전): `역할`, `kind`, `id`, `version`, `digest`; rows `snapshot`, `bundle`, `profile`.
- `contracts` (생성 계약): `계약`, `버전`, `무결성`, `검사`, `endpoint`, `capture`, `closure 노드`, `업무 적합성`, `의미 문맥`, `의미 문맥 검사`; one row per contract: id, contract version, integrity, check, endpoint, capture scope, closure nodes joined by `, `, business fit, context id, context check.
- `meaning` (의미 문맥 확인 기록): `계약`, `의미 문맥`, `항목`, `값`, `확인 상태`, `근거`, `검토자`; one row per field of each contract's context.
- `runs` (가상 실행): `계약`, `실행`, `버전`, `무결성`, `검사`, `상태`, `사례`, `일치`, `불일치`; one row per run: contract id, run id, the run's contract version (for example `2.13.0`, as `버전` of `contracts` is the contract's contract version), integrity, check, status, cases, matched, mismatched.
- `plans` (전환 계획): `계약`, `계획`, `무결성`, `검사`, `상태`, `실행`, `차단 사유`, then the six axes `dependencies`, `structure`, `representability`, `virtualTest`, `meaning`, `approval`; `실행` is the run id or absent; `차단 사유` the blockers joined by `, `.
- `damaged` (손상된 문서): `kind`, `id`, `version`, `digest`.

A cell shows `-` for `null`, an empty string or an empty list; every other value as its text (numbers in decimal). A section without rows has only its header row.

## 4. xlsx workbook

The same projection laid out as `../returns-2/RULES.md` section 2 lays out the return document: sheet `info` (rows `문서` / `해석 사슬 대조표`, `상태` / paragraph 1, `snapshot` / `<id> @ <version>`, `snapshot digest`, `sidecar revision`, `JSON 보고서 sha256`), then one sheet per HTML section, named by its id, holding the HTML table cell for cell. Every cell is an inline string; the package is deterministic.

## 5. Not here

Screens and the isolated browser acceptance (C5b). Adoption is the D3a-2 route (`../adoption-216-api/RULES.md`); format 1.1.0 named it in `scope` (D3a-2 changed `adoption` from `disabled-until-stage-d` and added `submission`). Submission is the D3b export (`../submission-229/RULES.md`); format 1.2.0 changed `submission` from `disabled-until-d3b` to `one-adoption-2.29.0`.
