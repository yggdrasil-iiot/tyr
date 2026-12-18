"""P4-F B2a: final tag exploration over a snapshot set stored in the sidecar (fixtures/solution-intake/explore-1/RULES.md).

Read only: one read-only connection to the sidecar, no write, no revision change. The closure is
interpretation_closure's; the stored decisions and assessments are the sidecar's. Every reply is a projection that
names its fields: nothing of a document is passed through whole, so a field added to a snapshot later does not reach
the screen without a rule here. Locators and reference text are returned so a reviewer can find the original; the
original bytes, payload locators and namespaces are not.
"""
from contextlib import closing
import interpretation_closure as cl
import interpretation_sidecar as sc

READ_ACCESS = {"read", "event"}


def _item(u):
    out = {k: u[k] for k in ("issueId", "code", "reason", "affectedNodeIds")}
    for k in ("nodeId", "edgeId", "locator"):
        if k in u: out[k] = u[k]
    return out


def _closure(snapshot, profile, endpoint):
    c = cl.closure(snapshot, endpoint, profile["body"]["limits"]["maxReferenceDepth"])
    return {"nodeIds": sorted(c["nodeIds"]), "edgeIds": sorted(c["edgeIds"]), "completeness": c["completeness"],
            "reasons": [{"code": r["code"], "ref": r["ref"]} for r in c["reasons"]]}


def _touches(u, closure):
    nodes, edges = set(closure["nodeIds"]), set(closure["edgeIds"])
    return u.get("nodeId") in nodes or u.get("edgeId") in edges or bool(nodes & set(u["affectedNodeIds"]))


def final_tags(snapshot):
    b = snapshot["body"]
    read = {e["targetNodeId"] for e in b["referenceEdges"]
            if e["relation"] != "contains" and e.get("access") in READ_ACCESS and "targetNodeId" in e}
    return sorted(n["nodeId"] for n in b["nativeNodes"] if n["kind"] == "tag" and n["nodeId"] not in read)


def _current(assessed):
    last = {}
    for digest, endpoint, _, _ in assessed: last[endpoint] = digest
    return last


def overview(snapshot, profile, assessed):
    b = snapshot["body"]; unresolved = sorted(b["unresolved"], key=lambda u: u["issueId"])
    parents = {}
    for e in sorted(b["referenceEdges"], key=lambda e: e["edgeId"]):
        if e["relation"] == "contains" and "targetNodeId" in e: parents.setdefault(e["targetNodeId"], e["owner"]["nodeId"])
    native = {n["nodeId"]: n for n in b["nativeNodes"]}; current = _current(assessed); tags = []
    for t in final_tags(snapshot):
        c = _closure(snapshot, profile, t)
        tags.append({"nodeId": t, "nativeId": native[t]["nativeId"], "completeness": c["completeness"],
                     "dependencies": len(c["nodeIds"]) - 1, "unresolved": [u["issueId"] for u in unresolved if _touches(u, c)],
                     "assessment": current.get(t)})
    return {"coverage": b["coverage"], "unresolved": [_item(u) for u in unresolved],
            "hierarchy": [{"nodeId": n["nodeId"], "nativeId": n["nativeId"], "kind": n["kind"], "parent": parents.get(n["nodeId"])}
                          for n in sorted(b["nativeNodes"], key=lambda n: n["nodeId"])],
            "tags": tags}


def endpoint_view(snapshot, profile, endpoint, decisions, assessed):
    b = snapshot["body"]; c = _closure(snapshot, profile, endpoint)
    nodes, edges = set(c["nodeIds"]), set(c["edgeIds"])
    touching = [u for u in sorted(b["unresolved"], key=lambda u: u["issueId"]) if _touches(u, c)]
    claims = {}
    for x in sorted(b["claims"], key=lambda x: x["claimId"]):
        claims.setdefault(x["subject"]["nodeId"], []).append(
            {"claimId": x["claimId"], "field": x["subject"]["field"], "value": x["value"], "evidenceBasis": x["evidenceBasis"],
             "status": x["status"], "locators": x["locators"]})
    claim_ids = {x["claimId"] for n in nodes for x in claims.get(n, [])}
    related = {"node": nodes, "edge": edges, "claim": claim_ids, "issue": {u["issueId"] for u in touching}}
    current = _current(assessed)
    return {"endpoint": endpoint, "closure": c,
            "nodes": [{"nodeId": n["nodeId"], "nativeId": n["nativeId"], "kind": n["kind"], "locator": n.get("locator"),
                       "claims": claims.get(n["nodeId"], [])} for n in sorted(b["nativeNodes"], key=lambda n: n["nodeId"]) if n["nodeId"] in nodes],
            "edges": [{"edgeId": e["edgeId"], "owner": e["owner"]["nodeId"], "field": e["owner"]["field"], "relation": e["relation"],
                       "access": e.get("access"), "resolution": e["resolution"], "targetText": e["targetText"], "targetNodeId": e.get("targetNodeId")}
                      for e in sorted(b["referenceEdges"], key=lambda e: e["edgeId"]) if e["edgeId"] in edges],
            "unresolved": [_item(u) for u in touching],
            "decisions": [d["digest"] for d in decisions if d["body"]["target"]["id"] in related.get(d["body"]["target"]["type"], set())],
            "assessments": [{"digest": digest, "current": current[e] == digest} for digest, e, _, _ in assessed if e == endpoint]}


def explore(store, value):
    db = store.path; sc._ready(db)
    if not isinstance(value, dict) or set(value) not in ({"snapshotDigest"}, {"snapshotDigest", "endpoint"}) \
            or not all(isinstance(v, str) for v in value.values()):
        raise sc.Refused(422, "sidecar.request", "keys")
    with closing(sc._open(sc.path(db), "ro")) as c:
        meta = sc._meta(c)
        row = c.execute(f"SELECT {sc.SET_COLUMNS} FROM sets WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (value["snapshotDigest"],)).fetchone()
        if row is None: raise sc.Refused(422, "sidecar.set-unknown")
        try: docs = sc._set_docs(c, row)
        except sc.BAD: raise sc.Refused(409, "sidecar.set-damaged", "integrity")
        review = sc._review(c, row, docs)
        decisions = [sc._doc(c, h) for _, h, _ in sc._chain(c, row[1])] if review == "ok" else []
        assessed = sc._assessments(c, row[1]) if review == "ok" else []
    snapshot, profile = docs["snapshot"], docs["profile"]
    head = {"snapshotDigest": row[1], "revision": meta["revision"], "review": review}
    if "endpoint" not in value: return dict(head, **overview(snapshot, profile, assessed))
    if value["endpoint"] not in {n["nodeId"] for n in snapshot["body"]["nativeNodes"]}: raise sc.Refused(422, "sidecar.endpoint-unknown")
    return dict(head, **endpoint_view(snapshot, profile, value["endpoint"], decisions, assessed))
