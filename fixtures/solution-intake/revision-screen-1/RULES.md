# Revision comparison and entry points (P4-F B4b)

The data preparation screen offers four ways in: a definition from one configuration, a comparison of two sources, a
comparison with an earlier configuration (a revision), and resuming a stored set. The first and the last already exist
(B2a import, explore and judge; B3 returns). B4b adds the two comparisons. These rules are written before the
implementation; `../sidecar-2/RULES.md` (reads, damage), `../explore-1/RULES.md` and `../transfer-1/RULES.md` apply
unless said otherwise.

## 1. Revision read

`PUT /api/interpretations-revision` with exactly `{fromDigest, toDigest}` is read only: it opens the sidecar read-only,
writes nothing and never changes the revision. It tells a reviewer, before any transfer, which node keys of the
earlier set S1 (`fromDigest`) have no node in the later set S2 (`toDigest`) and the other way round, and whether a
transfer S1→S2 can be requested now.

Checks, in this order, after the sidecar is `ready` (another state: 409 `sidecar.<state>`, as for every read):

| check | refusal |
| --- | --- |
| exactly the two keys, both strings, different | 422 `sidecar.request` |
| both snapshots stored | 422 `sidecar.set-unknown` |
| the documents of both sets still hold (integrity) | 409 `sidecar.set-damaged` |

A node key is `(namespace, nativeId)` as in the SI11 rules (`../revision-1.1.0/RULES.md` §2.1); a reviewer's mapping
and retirement name nodes by this key. The reply is

```
{from: <S1 snapshot pin>, to: <S2 snapshot pin>,
 onlyInFrom: [{namespace, nativeId, nodes: [{nodeId, kind}]}],
 onlyInTo:   [{namespace, nativeId, nodes: [{nodeId, kind}]}],
 transfer: <view> | null,
 blocked: null | "sidecar.set-damaged" | "sidecar.transfer-exists" | "sidecar.transfer-target-reviewed"}
```

- A snapshot pin is `{kind, id, version, digest}` of the snapshot document.
- `onlyInFrom` lists every key held by some S1 node and by no S2 node; `onlyInTo` every key held by some S2 node and by
  no S1 node. Lists are sorted by `namespace`, then `nativeId` (code point order); `nodes` are the nodes holding the key
  in that snapshot, sorted by `nodeId`. A key held by nodes on both sides is in neither list, even if more nodes hold it
  on one side. The lists ignore any stored mapping: they compare keys only, as the unmapped SI11 match does.
- `transfer` is the stored transfer from S1 to S2 as `/api/interpretations-transfers` shows it (`../transfer-1/RULES.md`
  §3), or `null` when none is stored. A transfer into S2 from another snapshot is not shown here.
- `blocked` is `null` when `PUT /api/interpretations-transfer` with these two digests would pass its set and target
  checks (`../transfer-1/RULES.md` §2), else the code of the first of these that fails: either set's review record is
  not `ok` (`sidecar.set-damaged`), a transfer into S2 is stored (`sidecar.transfer-exists`), S2 has decisions
  (`sidecar.transfer-target-reviewed`). It says nothing about the declaration, which the reviewer has not written yet.

## 2. Screen

The screen is a projection of the replies above and of the existing APIs; it holds no state of its own beyond the form
being filled. It must offer:

1. **Entry points** on the data preparation screen: from one configuration (the import form), compare two sources,
   compare with an earlier configuration, and resume (the stored sets).
2. **Two sources**: pick two stored sets; their final tags are shown side by side from `/api/interpretations-explore`
   (node id, native id, closure completeness, unresolved issues). Nothing is paired or merged automatically: the screen
   says so, and a reviewer who finds the same meaning records it as a decision (`refers-elsewhere`) on either set.
3. **Revision**: pick the earlier and the later set; the screen shows the two key lists and `blocked`. When `blocked`
   is `null` and no transfer is stored, a form takes the continuity statement (reviewer, reason, evidence references),
   renames (an `onlyInFrom` key to an `onlyInTo` key, with a reason) and retirements (an `onlyInFrom` key, with a
   reason), builds the declaration with `evidenceBasis: declared-by-reviewer` and the screen's current time as
   `declaredAt`, and sends `PUT /api/interpretations-transfer`. A refusal is shown with its code and changes nothing.
4. After a transfer, or when one is stored: integrity, the carried decisions, every verdict with its reasons, and the
   re-review list; each re-review entry opens the later set where its target can be found (the node itself for a node
   target, the set's final tags otherwise). An `orphaned` entry says it has no target in the later set.

## 3. Acceptance

A browser run in an isolated network (no route out; only loopback), on an empty workspace, follows the end condition
of plan stage B: import a synthetic configuration only; judge and hold issues of final tags; return the definition
document; reopen and find the same decisions, evidence and unresolved items; import the revised configuration, compare,
transfer and re-review what the changed dependencies touched. It also opens the two-source view. It records what each
step showed and checks that the workspace database was not changed by any of it.

## 4. Not here

Pairing two sources automatically or comparing their generation contracts (SI02 compares editor 2.7.0 contracts, which
the sidecar does not hold); conversion plans; how Bifrost reflects a transfer; reappearing keys and Mimir stable id
hints.
