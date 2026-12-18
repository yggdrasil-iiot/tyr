"""P4-F B2b: the single review report model (fixtures/solution-intake/review-1/RULES.md sections 2 and 3).

The screen and every returned file (B3) are projections of `report`. It reads on one read-only connection and never
writes. A decision records the reviewer's view beside the interpretation: it changes no closure, completeness or item.
"""
from contextlib import closing
import interpretation_explore as ex
import interpretation_sidecar as sc

EDGE_CODES = {"access-unknown", "edge-missing", "edge-ambiguous", "edge-external-required", "edge-unsupported"}
NODE_CODES = {"unexplained-leaf", "depth-limit"}
TYPE_ORDER = {"issue": 0, "edge": 1, "node": 2}
HELD = {"hold", "needs-evidence", "needs-correction"}


def _reason_target(r):
    if r["code"] == "unresolved-issue": return ("issue", r["ref"])
    if r["code"] in EDGE_CODES: return ("edge", r["ref"])
    if r["code"] in NODE_CODES: return ("node", r["ref"])
    if r["code"] == "evaluation-cycle": return ("node", r["ref"].split(",")[0])
    raise ValueError("reason " + r["code"])


def _status(target, decisions):
    last = "open"
    for d in decisions:
        if (d["body"]["target"]["type"], d["body"]["target"]["id"]) == target: last = d["body"]["decision"]
    return last


def issues(closure, touching, decisions):
    codes = {}
    for r in closure["reasons"]: codes.setdefault(_reason_target(r), set()).add(r["code"])
    for u in touching:
        if ("issue", u["issueId"]) not in codes: codes[("issue", u["issueId"])] = {"unresolved"}
    return [{"target": {"type": t, "id": i}, "codes": sorted(c), "status": _status((t, i), decisions)}
            for (t, i), c in sorted(codes.items(), key=lambda x: (TYPE_ORDER[x[0][0]], x[0][1]))]


def review_state(found):
    if not found: return "no-issues"
    statuses = {i["status"] for i in found}
    if "open" in statuses: return "open"
    return "held" if statuses & HELD else "settled"


def _decision_view(d):
    b = d["body"]
    out = {"digest": d["digest"], "id": d["id"], "target": b["target"], "decision": b["decision"], "reviewer": b["reviewer"],
           "reason": b["reason"], "decidedAt": b["decidedAt"], "evidenceRefs": b["evidenceRefs"]}
    if "proposedCorrection" in b: out["proposedCorrection"] = b["proposedCorrection"]
    return out


def build(pins, revision, docs, decisions, assessments):
    """The report from checked documents: `decisions` in chain order, `assessments` as (digest, endpoint, document)."""
    snapshot, profile = docs["snapshot"], docs["profile"]; b = snapshot["body"]
    native = {n["nodeId"]: n for n in b["nativeNodes"]}
    current = {}
    for digest, endpoint, doc in assessments: current[endpoint] = doc
    unresolved = sorted(b["unresolved"], key=lambda u: u["issueId"])
    endpoints, touched = [], {u["issueId"]: [] for u in unresolved}
    for e in sorted(set(ex.final_tags(snapshot)) | set(current)):
        c = ex._closure(snapshot, profile, e)
        touching = [u for u in unresolved if ex._touches(u, c)]
        for u in touching: touched[u["issueId"]].append(e)
        found = issues(c, touching, decisions); a = current.get(e)
        endpoints.append({"nodeId": e, "nativeId": native[e]["nativeId"], "completeness": c["completeness"], "reasons": c["reasons"],
                          "reviewState": review_state(found), "issues": found,
                          "assessment": None if a is None else {"digest": a["digest"], "axes": {k: v["status"] for k, v in a["body"]["axes"].items()}}})
    items = [{"issueId": u["issueId"], "code": u["code"], "reason": u["reason"], "status": _status(("issue", u["issueId"]), decisions),
              "endpoints": sorted(touched[u["issueId"]])} for u in unresolved]
    states = [e["reviewState"] for e in endpoints]
    return {"snapshot": pins["snapshot"], "bundle": pins["bundle"], "profile": pins["profile"], "revision": revision,
            "coverage": b["coverage"],
            "summary": {"endpoints": len(endpoints), "noIssues": states.count("no-issues"), "open": states.count("open"),
                        "held": states.count("held"), "settled": states.count("settled"), "unresolved": len(items),
                        "unresolvedOpen": sum(1 for i in items if i["status"] == "open"), "decisions": len(decisions)},
            "endpoints": endpoints, "unresolved": items, "decisions": [_decision_view(d) for d in decisions]}


def load(store, digest):
    """The checked state a report is built from: refuses a set whose bytes or review history no longer hold."""
    with closing(sc._open(sc.path(store.path), "ro")) as c:
        meta = sc._meta(c)
        row = c.execute(f"SELECT {sc.SET_COLUMNS} FROM sets WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (digest,)).fetchone()
        if row is None: raise sc.Refused(422, "sidecar.set-unknown")
        try: docs = sc._set_docs(c, row)
        except sc.BAD: raise sc.Refused(409, "sidecar.set-damaged", "integrity")
        if sc._review(c, row, docs) != "ok": raise sc.Refused(409, "sidecar.review-damaged")
        decisions = [sc._doc(c, h) for _, h, _ in sc._chain(c, row[1])]
        assessments = [(d, e, sc._doc(c, h)) for d, e, h, _ in sc._assessments(c, row[1])]
    return sc._pins(docs), meta["revision"], docs, decisions, assessments


def report(store, value):
    sc._ready(store.path)
    if not isinstance(value, dict) or set(value) != {"snapshotDigest"} or not isinstance(value["snapshotDigest"], str):
        raise sc.Refused(422, "sidecar.request", "keys")
    return build(*load(store, value["snapshotDigest"]))
