# Final tag exploration over the sidecar (P4-F B2a)

These rules define what the editor HTTP API returns when it explores a snapshot set stored in the interpretation
sidecar (`../sidecar-2/RULES.md`). Exploration only reads: it never changes the sidecar, its revision or any file.
They are written before the implementation and are the only input of the expected results in `oracle.json`.

## 1. Request

`PUT /api/interpretations-explore` with `{"snapshotDigest": d}` (the set overview) or
`{"snapshotDigest": d, "endpoint": nodeId}` (one endpoint). Checks, in this order:

1. The sidecar state is `ready`, else 409 `sidecar.<state>`.
2. The request has exactly these keys, with string values. Else 422 `sidecar.request`.
3. A stored set has a snapshot with this digest, else 422 `sidecar.set-unknown`; its `integrity` is `ok`, else
   409 `sidecar.set-damaged`. (A set whose `review` is `damaged` can still be explored; its decisions and
   assessments are then not listed and `review` says `damaged`.)
4. With `endpoint`: the snapshot has a native node with this `nodeId`, else 422 `sidecar.endpoint-unknown`.

Every reply has `snapshotDigest`, `revision` (the sidecar revision read) and `review` (the set's review state).

## 2. Closure

The closure of an endpoint is the one defined by `docs/P4-F-CLOSURE.md` for the snapshot's contract version, with
the profile's `maxReferenceDepth`. A reply carries `nodeIds`, `edgeIds` (both sorted), `completeness` and `reasons`
(each `{"code", "ref"}`) of it, nothing else.

An unresolved item touches an endpoint when its `nodeId`, its `edgeId` or any of its `affectedNodeIds` is in the
endpoint's closure (`nodeId` and `affectedNodeIds` against `nodeIds`, `edgeId` against `edgeIds`).

## 3. Overview reply

```
{"snapshotDigest", "revision", "review", "coverage", "unresolved": [item...], "hierarchy": [node...], "tags": [tag...]}
```

- `coverage`: the snapshot's `coverage` object as stored.
- `unresolved`: every unresolved item of the snapshot, sorted by `issueId`, each with exactly `issueId`, `code`,
  `reason`, `affectedNodeIds`, and `nodeId` / `edgeId` / `locator` when the item has them.
- `hierarchy`: every native node, sorted by `nodeId`, each `{"nodeId", "nativeId", "kind", "parent"}` where `parent`
  is the owner of the `contains` edge whose target is this node (the first by `edgeId` if several), or `null`.
- `tags`: the final tags, sorted by `nodeId`. A final tag is a node of kind `tag` that is not the target of any edge
  whose relation is not `contains` and whose access is `read` or `event`. (A tag that is only written, or only
  contained in a group, is final.) Each is
  `{"nodeId", "nativeId", "completeness", "dependencies", "unresolved", "assessment"}`: `completeness` of its closure,
  `dependencies` the number of closure nodes other than the tag itself, `unresolved` the sorted `issueId`s of the
  items that touch it, and `assessment` the digest of the current stored assessment of that endpoint, or `null`.

## 4. Endpoint reply

```
{"snapshotDigest", "revision", "review", "endpoint", "closure", "nodes": [...], "edges": [...], "unresolved": [...],
 "decisions": [...], "assessments": [...]}
```

- `closure`: section 2.
- `nodes`: the closure's nodes, sorted by `nodeId`, each `{"nodeId", "nativeId", "kind", "locator", "claims"}`
  (`locator` is `null` when absent); `claims` are the claims whose subject is that node, sorted by `claimId`, each
  `{"claimId", "field", "value", "evidenceBasis", "status", "locators"}` (`field` is the subject's field).
- `edges`: the closure's edges, sorted by `edgeId`, each `{"edgeId", "owner", "field", "relation", "access",
  "resolution", "targetText", "targetNodeId"}`; `owner` and `field` are the edge owner's node id and field; `access`
  and `targetNodeId` are `null` when absent.
- `unresolved`: the items that touch the endpoint, as in section 3, sorted by `issueId`.
- `decisions`: digests, in chain order, of the stored decisions about this snapshot whose target is a closure node, a
  closure edge, a claim whose subject is a closure node, or a touching unresolved item. Empty when `review` is
  `damaged`.
- `assessments`: the stored assessments of this endpoint, in storing order, each `{"digest", "current"}`. Empty when
  `review` is `damaged`.

## 5. What is never returned

Locators (artifact id and position) and reference text are returned so that a reviewer can find the original;
the original bytes are not. No reply carries a node's `payload`, `namespace` or `nativePath`, an edge's `basis`, any
other field not named above, or any stored byte sequence. The screen shows what the reply carries and nothing else.
