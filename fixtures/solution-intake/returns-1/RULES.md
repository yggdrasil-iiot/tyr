# Returned documents: JSON report and static HTML definition document (P4-F B3a)

`PUT /api/interpretations-return` returns one file built from the single review report model
(`../review-1/RULES.md` section 3) of a snapshot set stored in the interpretation sidecar. Both formats are
projections of the same model: the HTML document names the JSON report's SHA-256, so a reader can check that both came
from the same state. Written before the implementation; the only input of the expected results in `oracle.json`.

## 1. Request

`{"snapshotDigest": d, "format": "json" | "html"}`. Read only, like the report. Checks, in this order: sidecar state
(409 `sidecar.<state>`); exactly these two keys, `snapshotDigest` a string and `format` one of the two values (422
`sidecar.request`); the set (422 `sidecar.set-unknown`, 409 `sidecar.set-damaged`); a damaged review history (409
`sidecar.review-damaged`).

The reply is `{"fileName", "mediaType", "sha256", "content"}`: `content` the file's text, `sha256` the SHA-256 of its
UTF-8 bytes, `mediaType` `application/json` or `text/html; charset=utf-8`, `fileName`
`interpretation-<first 12 characters of the snapshot digest>-r<sidecar revision>.json` or `.html`.

## 2. JSON report

`content` is the UTF-8 JSON text of this object, keys sorted, indented by one space, followed by one newline:

```
{"kind": "tyr-interpretation-return", "formatVersion": "1.0.0", "snapshot", "bundle", "profile", "sidecarRevision",
 "coverage", "summary", "endpoints", "unresolved", "decisions"}
```

- `snapshot`, `bundle`, `profile`, `coverage`, `summary`, `decisions`: as in the report; `sidecarRevision` is the
  report's `revision`.
- `endpoints`: the report's endpoints, each with two more fields:
  - `nodes`: the endpoint's closure nodes, sorted by `nodeId`, each `{"nodeId", "nativeId", "kind", "locator",
    "claims"}` exactly as in the exploration endpoint reply (`../explore-1/RULES.md` section 4);
  - `edges`: the closure edges, sorted by `edgeId`, as in the exploration endpoint reply.
- `unresolved`: the report's items, each with one more field `locator` (the item's locator, or `null`).

Nothing else is copied: no payload, namespace, native path, edge basis or stored byte sequence. A claim value is
returned as the snapshot states it; how a secret value is marked in the snapshot contract is not decided yet (P4-F B1a
document, section 2), so this format adds no secret handling of its own beyond projecting named fields.

## 3. HTML definition document

`content` is one complete HTML document: `<!DOCTYPE html>`, `lang="ko"`, UTF-8, no `<script>`, no external resource
(no `src`, no `href` to anything but a fragment `#...`, no `@import` or `url(` in its style), at most one `<style>`
element. Every text taken from the model is HTML-escaped. A heading names the document "설정 기반 데이터 정의서" and a
paragraph states that it is a review record, not a Bifrost approval, and that undecided and unresolved items are not
confirmed values. A paragraph names the JSON report's SHA-256 as `JSON 보고서 sha256 <hex>` where `<hex>` is the
`sha256` the JSON format would return for the same state.

The body has these sections, in this order. Each is `<section id="<id>">` with one `<h2>` and one `<table>` with a
`<thead>` and a `<tbody>`; the rows of `<tbody>` are given below as cell lists (each cell one `<td>` whose text is the
value shown). A section without rows has an empty `<tbody>`. `-` stands for an absent or empty value. Values are
written as follows: a number in decimal; a locator as `<artifactId> <at>` where `<at>` is the compact JSON of its `at`
object with sorted keys (`{"kind":"text-line","line":2}`); a claim value as compact JSON; a list joined by `, `
unless said otherwise.

| id | rows (in order) | cells |
| --- | --- | --- |
| `pins` | snapshot, bundle, profile | role (`snapshot`, `bundle`, `profile`), kind, id, version, digest |
| `summary` | the summary fields in this order: endpoints, noIssues, open, held, settled, unresolved, unresolvedOpen, decisions | field name, value |
| `endpoints` | report endpoints in order | nodeId, nativeId, completeness, reviewState, number of issues, current assessment digest |
| `generation` | for each endpoint in order, its nodes in order | endpoint nodeId, nodeId, nativeId, kind, locator |
| `claims` | for each endpoint, each node, each claim, in order | endpoint nodeId, nodeId, claimId, field, value, evidenceBasis, status, locators joined by `; ` |
| `references` | for each endpoint, its edges in order | endpoint nodeId, edgeId, `<owner>.<field>`, relation, access, resolution, targetText, targetNodeId |
| `issues` | for each endpoint, its issues in order | endpoint nodeId, target type, target id, codes, status |
| `unresolved` | items in order | issueId, code, reason, status, endpoints, locator |
| `assessments` | endpoints that have a current assessment, in order | endpoint nodeId, digest, then the status of capture, structure, representation, virtualEquivalence, meaning, approval |
| `decisions` | decisions in chain order | position (1-based), decidedAt, reviewer, target type, target id, decision, reason, proposed correction as `<field> = <compact JSON value>`, evidenceRefs joined by `; ` |
