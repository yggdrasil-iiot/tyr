"""Editor 2.7.0: a generation contract that accounts for every claim of the closure with a role.

Shapes: the 2.4.0 graph shape, or one mapping that reads one source directly (cast steps only). Claim accounts give each
asserted claim of the closure one role; scale checks follow the scale role, not the field name `scale`, so a profile
that writes its scale under another field name is checked once a reviewer confirms that role. The checker computes how
the value can be represented (from the cast steps, unconfirmed roles and structure nodes left out), the unit relation of
the claims to the output unit, and lists the scale claims whose value it does not compare: Tyr does not read a vendor
scale text, so a graph coefficient is never compared here. Nothing is run; virtual equivalence is always not-run.
"""
import interpretation_contracts_23 as c23
import interpretation_contracts_24 as c24
import interpretation_intake as ii
from interpretation_intake import Violation

VERSION = "2.7.0"
KINDS = {"generation-contract"}
FIXED = ("dataType", "unit", "scale", "address", "state")
FREE_ROLES = ("scale", "structure", "other")
ORDER = ("representable", "conditional", "lossy", "unsupported")
EXACT_TO_DOUBLE = {"Int16", "UInt16", "Int32", "UInt32", "Float32", "Float64", "Double"}
INEXACT_TO_DOUBLE = {"Int64", "Decimal"}
SAFE_TO_INT32 = {"Int16", "UInt16", "Int32"}
RANGE_TO_INT32 = {"UInt32", "Int64"}
ROUND_TO_INT32 = {"Float32", "Float64", "Double", "Decimal"}


def _own(doc):
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") not in KINDS: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, doc["kind"])
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{doc['kind']}:{doc['id']}")


def claim_roles(b, snapshot, side, known):
    """Step 5: every asserted closure claim once, with a role its field allows. Returns (roles, reasons)."""
    claims = side["claims"]
    wanted = sorted(i for i, cl in claims.items() if cl["status"] == "asserted" and cl["subject"]["nodeId"] in side["inside"])
    listed = [x["claimId"] for x in b["claimAccounts"]]
    if sorted(listed) != wanted or len(set(listed)) != len(listed): raise Violation("editor.claim-accounts-mismatch", side["endpoint"])
    roles, reasons = {}, []
    for x in sorted(b["claimAccounts"], key=lambda x: x["claimId"]):
        i, role, field = x["claimId"], x["role"], claims[x["claimId"]]["subject"]["field"]
        if field in FIXED:
            if role != field or "decisionRef" in x: raise Violation("editor.claim-role-invalid", i)
        else:
            if role not in FREE_ROLES: raise Violation("editor.claim-role-invalid", i)
            if "decisionRef" in x:
                d = ii._decision(x["decisionRef"], known)
                if (d["body"]["decision"], d["body"]["evidenceBasis"]) != ("confirm", "declared-by-reviewer"): raise Violation("editor.declaration-not-confirmed", d["id"])
                if d["body"]["target"] != {"type": "claim", "id": i}: raise Violation("editor.claim-role-invalid", i)
            elif role != "other": raise Violation("editor.claim-role-invalid", i)
            else: reasons.append(("conditional", f"claim-role-unconfirmed:{i}"))
        roles[i] = role
    return roles, reasons


def cast_reasons(start, transform):
    """Reasons the mapping's cast steps give, in step order, starting from the type before the first step."""
    out, t = [], start
    for step in transform:
        d, exact = step["to"], step["rounding"] == "exact"
        if d == t: continue
        if d == "Double":
            if t in INEXACT_TO_DOUBLE: out.append(("conditional", f"inexact-fault:{t}->Double") if exact else ("lossy", f"precision:{t}->Double"))
            elif t not in EXACT_TO_DOUBLE: out.append(("unsupported", f"cast-input:{t}->Double"))
        elif d == "Int32":
            if t in ROUND_TO_INT32: out += [("conditional", f"inexact-fault:{t}->Int32") if exact else ("lossy", f"rounding:{t}->Int32"), ("conditional", f"overflow-unverified:{t}->Int32")]
            elif t in RANGE_TO_INT32: out.append(("conditional", f"overflow-unverified:{t}->Int32"))
            elif t not in SAFE_TO_INT32: out.append(("unsupported", f"cast-input:{t}->Int32"))
        else: out.append(("unsupported", f"cast-input:{t}->{d}"))
        t = d
    return out


def _upstream(graphs, dep_nodes):
    """For each dependency graph node, the graph nodes it depends on (strictly), through node and graph references."""
    memo = {}

    def up(k):
        if k in memo: return memo[k]
        n = next(x for x in graphs[k[0]]["nodes"] if x["nodeId"] == k[1]); found = set()
        for v in n["inputs"].values():
            if v["kind"] == "node": j = (k[0], v["nodeId"])
            elif v["kind"] == "graph": j = (c24._key(v["graphRef"]), v["nodeId"])
            else: continue
            found |= {j} | up(j)
        memo[k] = frozenset(found)
        return memo[k]

    return {k: up(k) for k in dep_nodes}


def check_generation_contract_27(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts=()):
    """One 2.7.0 generation contract. Refuses with one code; otherwise returns verdicts and blockers."""
    _own(contract); b = contract["body"]
    side = c24.snapshot_side(b, snapshot, bundle, profile, decisions)
    r = b["semanticContextRef"]
    if not isinstance(context, dict) or [r[k] for k in ("kind", "contractVersion", "id", "version", "digest")] != [context.get(k) for k in ("kind", "contractVersion", "id", "version", "digest")]:
        raise Violation("pin.semantic-context-mismatch", r["id"])
    meaning = c23.check_semantic_context_23(context, wire, previous_contexts)
    side = side()

    a = b["assembly"]; cb = context["body"]
    if (a["semanticDefinition"], a["memberPath"]) != (cb["semanticDefinition"], cb["memberPath"]): raise Violation("pin.semantic-context-mismatch", "semanticDefinition/memberPath")
    semantic, target, mapping_set = (c23.wire_document(a[k], wire) for k in ("semanticDefinition", "targetInstance", "mappingSet"))
    graphs, sources = {}, {}
    for p in a["graphs"]:
        if c24._key(p) in graphs: raise Violation("editor.graph-pins-mismatch", f"{p['id']}:{p['version']}")
        graphs[c24._key(p)] = c23.wire_document(p, wire)
    for p in a["sources"]:
        if c24._key(p) in sources: raise Violation("editor.input-pins-mismatch", f"{p['id']}:{p['version']}")
        sources[c24._key(p)] = c23.wire_document(p, wire)
    m = next((x for x in mapping_set["mappings"] if x["mappingId"] == a["mappingId"]), None)
    if m is not None and m["valueRef"]["kind"] != a["shape"]: raise Violation("editor.assembly-shape-unsupported", a["shape"])
    if a["shape"] == "source" and graphs: raise Violation("editor.graph-pins-mismatch", "source")

    known = {d["digest"]: d for d in decisions}
    roles, reasons = claim_roles(b, snapshot, side, known)
    claims = side["claims"]
    scale_claims = {i for i, role in roles.items() if role == "scale"}
    structure_nodes = {claims[i]["subject"]["nodeId"] for i, role in roles.items() if role == "structure"}
    edges = {e["edgeId"]: e for e in side["sb"]["referenceEdges"]}

    def hook(w):
        accounts, zone, dep_nodes, graphs_, mapping = w["accounts"], w["zone"], w["dep_nodes"], w["graphs"], w["mapping"]
        named = {nid: {k for g in x.get("graphNodes", []) for k in dep_nodes if (k[0][0], k[1]) == (g["graphId"], g["nodeId"])} for nid, x in accounts.items()}
        found = list(reasons)
        # Structure: nothing the graph may use carries word order, array bounds or an element index.
        for nid in sorted(structure_nodes):
            if zone[nid] != "after-read": continue
            if accounts[nid]["account"] == "represented-by-graph": raise Violation("editor.node-account-invalid", nid)
            found.append(("unsupported", f"structure-not-represented:{nid}"))
        # Transform order: a product node that feeds another must be carried upstream of it, or by the same graph node.
        up = _upstream(graphs_, dep_nodes)
        for i in sorted(side["computed"]["edgeIds"]):
            e = edges[i]
            if e["resolution"] != "resolved" or e["relation"] == "contains": continue
            y, x = e["owner"]["nodeId"], e["targetNodeId"]
            if zone.get(y) != "after-read" or accounts[y]["account"] != "represented-by-graph" or accounts.get(x, {}).get("account") != "represented-by-graph": continue
            if any(not any(gx == gy or gx in up[gy] for gx in named[x]) for gy in named[y]): raise Violation("editor.transform-order-mismatch", y)
        # Representation: from the cast steps, after the reasons above.
        if w["result"] is None: start = next(iter(w["sources"].values()))["rawRepresentation"]["valueType"]
        else: start = next(n for n in graphs_[w["result"]]["nodes"] if n["nodeId"] == mapping["valueRef"]["nodeId"])["valueType"]
        found += cast_reasons(start, mapping["transform"])
        status = max((s for s, _ in found), key=ORDER.index, default="representable")
        # Unit relation: the unit claims of the closure against the output unit.
        out_unit = c23._unit_text(mapping["outputUnit"])
        claimed = sorted({claims[i]["value"] for i, role in roles.items() if role == "unit"})
        converts = {(n["from"], n["to"]) for k in dep_nodes for n in graphs_[k[0]]["nodes"] if n["nodeId"] == k[1] and n["op"] == "unit-convert"}
        if not claimed: unit = "unclaimed"
        elif claimed == [out_unit]: unit = "same"
        elif all(v == out_unit or (v, out_unit) in converts for v in claimed): unit = "converted"
        else: unit = "declared-synonym"
        compared = sorted(i for i in scale_claims if accounts[claims[i]["subject"]["nodeId"]]["account"] == "represented-by-graph")
        return {"pre": [f"representation:{status}"] if status != "representable" else [],
                "post": [f"scale-value-not-compared:{i}" for i in compared],
                "extra": {"representation": {"status": status, "reasons": [x for _, x in found]}, "unitRelation": unit,
                          "scaleValues": [{"claimId": i, "compared": "not-compared"} for i in compared]}}

    return c24.assess(b, side, snapshot, profile, decisions, meaning, semantic, target, mapping_set, graphs, sources, a["mappingId"], a["memberPath"],
                      exact_pins=True, direct=True, scale_claims=scale_claims, hook=hook)
