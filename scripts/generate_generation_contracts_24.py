"""Synthetic fixtures for editor 2.4.0 generation contracts (graph shape).

Written by Tyr: a small 1.1.0 snapshot set, synthetic-calc-like, with a two-input calculation and a scaled tag; wire
documents with value graphs; 2.3.0 semantic contexts; review decisions; contracts and refused variants. No product
file and no interpreter output. `--check` fails when a generated file is out of date. Expected results live in
oracle.json, written separately from RULES.md and these files.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
from generate_synthetic_profiles import Set

OUT = R/"fixtures/solution-intake/generation-contract-2.4.0"
SET_DIR = "set"
EQ = "syn-calc-line1"
URN = "urn:tyr:concept:syn-calc."
EVIDENCE = [{"artifactId": "synthetic-calc-like-manual", "locator": {"kind": "text-line", "line": 1}}]
raw, wpin, ref, stamp, dump = g23.raw, g23.wpin, g23.ref, g23.stamp, g23.dump
KNOWN = g23.KNOWN
CAST = {"op": "cast", "to": "Double", "overflow": "error", "rounding": "half-even"}


# ---- the snapshot set ----
def calc_set():
    s = Set("synthetic-calc-like", "synthetic-calc-like", "declared-complete", 6, [("calc", "c" * 63 + "1")], 0)
    s.node("n.c-plc", "PLC1", "connection"); s.claim("c.c-plc-address", "n.c-plc", "address", "192.0.2.20")
    s.node("n.c-in-raw", "Line1.PressInRaw"); s.edge("e.c-in-raw-plc", "n.c-in-raw", "reference", "read", "n.c-plc", field="device")
    s.claim("c.c-in-raw-address", "n.c-in-raw", "address", "40201")
    s.node("n.c-in", "Line1.PressIn"); s.edge("e.c-in-raw", "n.c-in", "input", "read", "n.c-in-raw")
    s.claim("c.c-in-scale", "n.c-in", "scale", "0.1", claims=["c.c-in-raw-address"])
    s.claim("c.c-in-unit", "n.c-in", "unit", "kPa"); s.claim("c.c-in-type", "n.c-in", "dataType", "Double")
    s.node("n.c-out", "Line1.PressOut"); s.edge("e.c-out-plc", "n.c-out", "reference", "read", "n.c-plc", field="device")
    s.claim("c.c-out-unit", "n.c-out", "unit", "kPa")
    s.node("n.c-op", "Line1.PressDrop#calc", "operation", "stateless")
    s.edge("e.c-op-in", "n.c-op", "input", "read", "n.c-in", field="left"); s.edge("e.c-op-out", "n.c-op", "input", "read", "n.c-out", field="right")
    s.node("n.c-filter", "Policy.Filter", "policy"); s.claim("c.c-filter", "n.c-filter", "filter", "low-pass 2 s")
    s.node("n.c-drop", "Line1.PressDrop"); s.edge("e.c-drop-op", "n.c-drop", "input", "read", "n.c-op")
    s.edge("e.c-drop-filter", "n.c-drop", "policy", "read", "n.c-filter", field="filter"); s.claim("c.c-drop-unit", "n.c-drop", "unit", "kPa")
    s.node("n.c-l2-in", "Line2.PressIn"); s.edge("e.c-l2-in-plc", "n.c-l2-in", "reference", "read", "n.c-plc", field="device")
    s.node("n.c-temp-raw", "Line1.TempRaw"); s.edge("e.c-temp-raw-plc", "n.c-temp-raw", "reference", "read", "n.c-plc", field="device")
    s.claim("c.c-temp-raw-type", "n.c-temp-raw", "dataType", "Int32")
    s.node("n.c-temp", "Line1.Temp"); s.edge("e.c-temp-raw", "n.c-temp", "input", "read", "n.c-temp-raw")
    s.claim("c.c-temp-scale", "n.c-temp", "scale", "0.1"); s.claim("c.c-temp-unit", "n.c-temp", "unit", "Cel")
    return s.documents()


# ---- wire ----
SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-calc-line1-model", "version": "1.0.0", "members": [
    {"memberId": "press-drop", "name": "press-drop", "semanticId": URN + "press-drop", "description": "Synthetic Line1 pressure drop.", "valueType": "Double", "unit": KNOWN("kPa"), "role": "measurement", "range": None},
    {"memberId": "temp", "name": "temp", "semanticId": URN + "temp", "description": "Synthetic Line1 temperature.", "valueType": "Double", "unit": KNOWN("Cel"), "role": "measurement", "range": None}]}
TARGET = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": EQ, "version": "1.0.0", "equipmentInstanceId": EQ,
          "label": "Synthetic calc Line1 (generation contract fixture)", "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}


def source(sid, tag, vt, unit, stage, eq=EQ):
    s = g23.source(sid, tag, vt, unit, stage=stage, eq=eq)
    s["access"].update(solutionInstanceRef="syn-calc-1", solutionName="synthetic-calc-like"); s["evidenceRefs"] = EVIDENCE
    return s


SOURCES = {
    "in": source("syn-c-press-in", "Line1.PressIn", "Double", KNOWN("kPa"), "already-engineered"),
    "out": source("syn-c-press-out", "Line1.PressOut", "Double", KNOWN("kPa"), "raw"),
    "temp-raw": source("syn-c-temp-raw", "Line1.TempRaw", "Int32", KNOWN("1"), "raw"),
    "l2-in": source("syn-c-l2-press-in", "Line2.PressIn", "Double", KNOWN("kPa"), "already-engineered"),
    "in-raw-stage": source("syn-c-press-in-raw-stage", "Line1.PressIn", "Double", KNOWN("kPa"), "raw"),
    "in-raw": source("syn-c-press-in-raw", "Line1.PressInRaw", "Int32", KNOWN("1"), "raw"),
}


def src(k): return {"kind": "source", "sourceRef": {"id": SOURCES[k]["id"], "version": "1.0.0"}}
def gref(gid, nid): return {"kind": "graph", "graphRef": {"id": gid, "version": "1.0.0"}, "nodeId": nid}
def nref(nid): return {"kind": "node", "nodeId": nid}
def node(nid, op, inputs, vt="Decimal", unit="kPa", **extra): return {"nodeId": nid, "op": op, "inputs": inputs, "valueType": vt, "unit": KNOWN(unit), "evidenceRefs": EVIDENCE, **extra}
def graph(gid, nodes, eq=EQ): return {"kind": "value-graph", "schemaVersion": "2.17.0", "id": gid, "version": "1.0.0", "equipmentInstanceId": eq, "nodes": nodes}


LIN = {"factor": "0.1", "offset": "0"}
GRAPHS = {
    "common": graph("syn-calc-common", [node("out", "identity", {"value": src("out")}, vt="Double")]),
    "drop": graph("syn-calc-drop", [node("drop", "subtract", {"left": src("in"), "right": gref("syn-calc-common", "out")})]),
    "temp": graph("syn-calc-temp", [node("temp", "linear", {"value": src("temp-raw")}, unit="Cel", **LIN)]),
    "temp-noscale": graph("syn-calc-temp-noscale", [node("temp", "identity", {"value": src("temp-raw")}, vt="Int32", unit="Cel")]),
    "drop-rescaled": graph("syn-calc-drop-rescaled", [node("in10", "linear", {"value": src("in")}, **LIN),
                                                      node("drop", "subtract", {"left": nref("in10"), "right": gref("syn-calc-common", "out")})]),
    "drop-l2": graph("syn-calc-drop-l2", [node("drop", "subtract", {"left": src("l2-in"), "right": gref("syn-calc-common", "out")})]),
    "drop-nested": graph("syn-calc-drop-nested", [node("drop", "subtract", {"left": src("in"), "right": src("in-raw")})]),
    "drop-raw-stage": graph("syn-calc-drop-raw-stage", [node("drop", "subtract", {"left": src("in-raw-stage"), "right": gref("syn-calc-common", "out")})]),
    "decode": graph("syn-calc-decode", [node("temp", "decode-u32-words", {"low": src("temp-raw"), "high": src("temp-raw")}, vt="UInt32", unit="1")]),
    "unused": graph("syn-calc-unused", [node("out", "identity", {"value": src("out")}, vt="Double")]),
}
TEMPORAL = g23.TEMPORAL


def mapping(mid, gid, nid, member, unit, transform=(CAST,)):
    return {"mappingId": mid, "valueRef": gref(gid, nid), "memberPath": [{"kind": "member", "memberId": member}], "transform": list(transform),
            "outputUnit": KNOWN(unit), "invalidValuePolicy": "bad-quality", "evidenceRefs": EVIDENCE, "temporalPolicy": TEMPORAL}


MAPPING_SET = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-calc-line1-mapping", "version": "1.0.0", "equipmentInstanceId": EQ,
               "targetInstanceRef": {"id": EQ, "version": "1.0.0"}, "mappings": [
    mapping("drop", "syn-calc-drop", "drop", "press-drop", "kPa"), mapping("temp", "syn-calc-temp", "temp", "temp", "Cel"),
    mapping("temp-noscale", "syn-calc-temp-noscale", "temp", "temp", "Cel"), mapping("drop-rescaled", "syn-calc-drop-rescaled", "drop", "press-drop", "kPa"),
    mapping("drop-l2", "syn-calc-drop-l2", "drop", "press-drop", "kPa"), mapping("drop-nested", "syn-calc-drop-nested", "drop", "press-drop", "kPa"),
    mapping("drop-raw-stage", "syn-calc-drop-raw-stage", "drop", "press-drop", "kPa"), mapping("decode", "syn-calc-decode", "temp", "temp", "Cel"),
    mapping("drop-mapping-linear", "syn-calc-drop", "drop", "press-drop", "kPa", transform=(CAST, {"op": "linear", "factor": "0.1", "offset": "0"})),
    {"mappingId": "temp-direct", "valueRef": {"kind": "source", "sourceRef": {"id": SOURCES["temp-raw"]["id"], "version": "1.0.0"}},
     "memberPath": [{"kind": "member", "memberId": "temp"}], "transform": [], "outputUnit": KNOWN("1"), "invalidValuePolicy": "bad-quality", "evidenceRefs": EVIDENCE}]}
# A PLC register source (no sourceKind) read through a graph, kept out of SOURCES, GRAPHS and MAPPING_SET so the other cases' pins stay as they were.
PLC = g23.plc_source("syn-c-temp-plc", EQ, KNOWN("Cel"))
PLC_GRAPH = graph("syn-calc-temp-plc", [node("temp", "identity", {"value": {"kind": "source", "sourceRef": {"id": PLC["id"], "version": "1.0.0"}}}, vt="UInt16", unit="Cel")])
PLC_MAPPING_SET = dict(MAPPING_SET, id="syn-calc-line1-plc-mapping", mappings=[mapping("temp-plc", "syn-calc-temp-plc", "temp", "temp", "Cel")])
# A solution-tag source whose tag path names the connection node (PLC1), likewise kept apart.
CONN = source("syn-c-plc-node", "PLC1", "Double", KNOWN("Cel"), "already-engineered")
CONN_GRAPH = graph("syn-calc-temp-conn", [node("temp", "identity", {"value": {"kind": "source", "sourceRef": {"id": CONN["id"], "version": "1.0.0"}}}, vt="Double", unit="Cel")])
CONN_MAPPING_SET = dict(MAPPING_SET, id="syn-calc-line1-conn-mapping", mappings=[mapping("temp-conn", "syn-calc-temp-conn", "temp", "temp", "Cel")])
WIRE = {"semantic.json": SEMANTIC, "target.json": TARGET, "mapping-set.json": MAPPING_SET,
        **{f"source-{k}.json": v for k, v in SOURCES.items()}, **{f"graph-{k}.json": v for k, v in GRAPHS.items()},
        "source-plc.json": PLC, "graph-plc.json": PLC_GRAPH, "mapping-set-plc.json": PLC_MAPPING_SET,
        "source-connection.json": CONN, "graph-connection.json": CONN_GRAPH, "mapping-set-connection.json": CONN_MAPPING_SET}


# ---- contexts and decisions ----
def context(member, definition):
    c = g23.context(member, definition)
    b = c["body"]; b["semanticDefinition"] = wpin(SEMANTIC); c["id"] = f"synthetic/gc24/context-{member}"
    return stamp(c)


CONTEXTS = {"press-drop": context("press-drop", "Pressure drop across Line1's filter, inlet minus outlet."),
            "temp": context("temp", "Temperature of Line1.")}


def decisions(snapshot):
    specs = [("in-unit", "n.c-in", "Line1.PressIn is read in kPa as the product states."),
             ("out-type", "n.c-out", "Line1.PressOut is read as Double."),
             ("drop-type", "n.c-drop", "The pressure drop is published as Double."),
             ("drop-node", "n.c-drop", "Line1.PressDrop is the result of its calculation; the graph's subtract carries it."),
             ("op-node", "n.c-op", "The calculation is inlet minus outlet; the graph's subtract carries it."),
             ("drop-fit", "n.c-drop", "Line1.PressDrop is the pressure drop the context describes."),
             ("temp-raw-unit", "n.c-temp-raw", "Line1.TempRaw is a raw count without unit."),
             ("temp-type", "n.c-temp", "The temperature is published as Double."),
             ("temp-node", "n.c-temp", "Line1.Temp is TempRaw times 0.1; the graph's linear node carries the scale."),
             ("temp-fit", "n.c-temp", "Line1.Temp is the line temperature the context describes.")]
    out, previous = {}, None
    for i, (name, nid, reason) in enumerate(specs):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/gc24/decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": "node", "id": nid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-a", "reason": reason, "decidedAt": f"2026-12-18T11:00:{i:02d}Z", "previousDecisionDigest": previous,
                            "evidenceRefs": ["synthetic line notes"]}})
        out[name] = d; previous = d["digest"]
    return out


# ---- contracts ----
def by(d): return {"decisionRef": ref(d)}
def fact(target, field, wire_value, considered, basis): return {"target": target, "field": field, "wireValue": wire_value, "claimsConsidered": considered, "basis": basis}
def inp(k): return {"kind": "input", "sourceId": SOURCES[k]["id"]}
OUT_T = {"kind": "output"}
def acct(n, a, why, gnodes=None, d=None):
    x = {"nodeId": n, "account": a, "reason": why}
    if gnodes: x["graphNodes"] = [{"graphId": gi, "nodeId": ni} for gi, ni in gnodes]
    if d: x["decisionRef"] = ref(d)
    return x


def contract(name, endpoint, member, mapping_id, source_keys, graph_keys, bindings, facts, accounts, policies, fit, loss, docs):
    s, b, p = docs["interpretation-snapshot.json"], docs["source-bundle.json"], docs["interpretation-profile.json"]
    nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[member]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": "graph", "sources": [wpin(SOURCES[k]) for k in source_keys], "graphs": [wpin(GRAPHS[k]) for k in graph_keys],
                         "semanticDefinition": wpin(SEMANTIC), "targetInstance": wpin(TARGET), "mappingSet": wpin(MAPPING_SET),
                         "mappingId": mapping_id, "memberPath": [{"kind": "member", "memberId": member}]},
            "inputBindings": [{"sourceId": SOURCES[k]["id"], "nativeNodeId": n} for k, n in bindings],
            "valueFacts": facts, "nodeAccounts": accounts, "containedNodes": [], "inboundWrites": [], "policies": policies,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.4.0", "id": f"synthetic/gc24/contract-{name}", "version": "1.0.0", "body": body})


def valid(docs, ds):
    drop = contract("drop", "n.c-drop", "press-drop", "drop", ["in", "out"], ["drop", "common"], [("in", "n.c-in"), ("out", "n.c-out")],
                    [fact(inp("in"), "valueType", "Double", ["c.c-in-type"], {"claimIds": ["c.c-in-type"]}),
                     fact(inp("in"), "unit", "kPa", ["c.c-in-unit"], {"claimIds": ["c.c-in-unit"]}),
                     fact(inp("out"), "valueType", "Double", [], by(ds["out-type"])),
                     fact(inp("out"), "unit", "kPa", ["c.c-out-unit"], {"claimIds": ["c.c-out-unit"]}),
                     fact(OUT_T, "valueType", "Double", [], by(ds["drop-type"])),
                     fact(OUT_T, "unit", "kPa", ["c.c-drop-unit"], {"claimIds": ["c.c-drop-unit"]})],
                    [acct("n.c-drop", "represented-by-graph", "the subtract is the published value", [("syn-calc-drop", "drop")], ds["drop-node"]),
                     acct("n.c-op", "represented-by-graph", "inlet minus outlet", [("syn-calc-drop", "drop")], ds["op-node"]),
                     acct("n.c-filter", "not-represented", "the graph has no low-pass filter"),
                     acct("n.c-in", "source-input", "read as Line1.PressIn"), acct("n.c-out", "source-input", "read as Line1.PressOut"),
                     acct("n.c-in-raw", "computed-by-product", "the product scales the raw register"),
                     acct("n.c-plc", "computed-by-product", "the product reads the PLC")],
                    g23.FULL_POLICIES, {"status": "confirmed", "decisionRef": ref(ds["drop-fit"])}, "lossy", docs)
    temp = contract("temp", "n.c-temp", "temp", "temp", ["temp-raw"], ["temp"], [("temp-raw", "n.c-temp-raw")],
                    [fact(inp("temp-raw"), "valueType", "Int32", ["c.c-temp-raw-type"], {"claimIds": ["c.c-temp-raw-type"]}),
                     fact(inp("temp-raw"), "unit", "1", [], by(ds["temp-raw-unit"])),
                     fact(OUT_T, "valueType", "Double", [], by(ds["temp-type"])),
                     fact(OUT_T, "unit", "Cel", ["c.c-temp-unit"], {"claimIds": ["c.c-temp-unit"]})],
                    [acct("n.c-temp", "represented-by-graph", "the linear node applies the 0.1 scale", [("syn-calc-temp", "temp")], ds["temp-node"]),
                     acct("n.c-temp-raw", "source-input", "read as Line1.TempRaw"), acct("n.c-plc", "computed-by-product", "the product reads the PLC")],
                    g23.FULL_POLICIES, {"status": "confirmed", "decisionRef": ref(ds["temp-fit"])}, "none", docs)
    return {"drop": drop, "temp": temp}


def variants(v, ds):
    out = []

    def var(name, base, change, restamp=True, **extra):
        d = copy.deepcopy(v[base]); old = d.pop("digest"); change(d["body"])
        out.append((name, base, stamp(d) if restamp else dict(d, digest=old), extra))

    def put(*pv):
        *path, value = pv
        def f(b):
            t = b
            for k in path[:-1]: t = t[k]
            t[path[-1]] = value
        return f

    def account(nid, **kw):
        def f(b):
            x = next(a for a in b["nodeAccounts"] if a["nodeId"] == nid); x.update(kw)
            for k in [k for k, val in kw.items() if val is None]: x.pop(k)
        return f

    def facts(i, **kw):
        def f(b): b["valueFacts"][i].update(kw)
        return f

    def assembly(mapping_id, sources, graphs, bindings=None):
        def f(b):
            b["assembly"].update(mappingId=mapping_id, sources=[wpin(SOURCES[k]) for k in sources], graphs=[wpin(GRAPHS[k]) for k in graphs])
            if bindings is not None: b["inputBindings"] = [{"sourceId": SOURCES[k]["id"], "nativeNodeId": n} for k, n in bindings]
        return f

    out.append(("version-2-3-0", "temp", None, {"file": "../generation-contract-2.3.0/valid/temp.json"}))
    var("digest-not-restamped", "temp", put("interpretationLoss", "unknown"), restamp=False)
    var("shape-mapping", "temp", put("assembly", "shape", "mapping"))
    var("direct-source-mapping", "temp", assembly("temp-direct", ["temp-raw"], ["temp"]))
    var("mapping-transform-linear", "drop", put("assembly", "mappingId", "drop-mapping-linear"))
    var("graph-pin-missing", "drop", assembly("drop", ["in", "out"], ["drop"]))
    var("input-node-connection", "temp", lambda b: (b["assembly"].update(mappingSet=wpin(CONN_MAPPING_SET), mappingId="temp-conn", sources=[wpin(CONN)], graphs=[wpin(CONN_GRAPH)]),
                                                    b.update(inputBindings=[{"sourceId": CONN["id"], "nativeNodeId": "n.c-plc"}])))
    var("source-plc-register", "temp", lambda b: b["assembly"].update(mappingSet=wpin(PLC_MAPPING_SET), mappingId="temp-plc", sources=[wpin(PLC)], graphs=[wpin(PLC_GRAPH)]))
    var("graph-pin-unused", "drop", assembly("drop", ["in", "out"], ["drop", "common", "unused"]))
    var("source-pin-missing", "drop", assembly("drop", ["in"], ["drop", "common"]))
    var("source-pin-unused", "temp", assembly("temp", ["temp-raw", "out"], ["temp"]))
    var("graph-op-unsupported", "temp", assembly("decode", ["temp-raw"], ["decode"]))
    var("input-other-line", "drop", assembly("drop-l2", ["l2-in", "out"], ["drop-l2", "common"]))
    var("input-nested", "drop", assembly("drop-nested", ["in", "in-raw"], ["drop-nested"], [("in", "n.c-in"), ("in-raw", "n.c-in-raw")]))
    var("input-binding-wrong-node", "drop", lambda b: b["inputBindings"][1].update(nativeNodeId="n.c-plc"))
    var("input-binding-missing", "drop", lambda b: b["inputBindings"].pop(1))
    def regraph(gid):
        def f(b):
            for x in b["nodeAccounts"]:
                for g in x.get("graphNodes", []): g["graphId"] = gid
        return f

    def resource(old, new):
        def f(b):
            for x in b["valueFacts"]:
                if x["target"].get("sourceId") == SOURCES[old]["id"]: x["target"]["sourceId"] = SOURCES[new]["id"]
        return f

    var("scaled-input-raw-stage", "drop", lambda b: (assembly("drop-raw-stage", ["in-raw-stage", "out"], ["drop-raw-stage", "common"], [("in-raw-stage", "n.c-in"), ("out", "n.c-out")])(b),
                                                     regraph("syn-calc-drop-raw-stage")(b), resource("in", "in-raw-stage")(b)))
    var("scaled-input-rescaled", "drop", lambda b: (assembly("drop-rescaled", ["in", "out"], ["drop-rescaled", "common"])(b), regraph("syn-calc-drop-rescaled")(b)))
    var("scale-not-represented", "temp", lambda b: (assembly("temp-noscale", ["temp-raw"], ["temp-noscale"])(b),
                                                    b["nodeAccounts"][0].update(graphNodes=[{"graphId": "syn-calc-temp-noscale", "nodeId": "temp"}]),
                                                    b["valueFacts"][2].update(basis=by(ds["temp-type"]))))
    var("after-read-computed-by-product", "drop", account("n.c-op", account="computed-by-product", graphNodes=None, decisionRef=None))
    var("before-read-represented", "drop", account("n.c-in-raw", account="represented-by-graph", graphNodes=[{"graphId": "syn-calc-drop", "nodeId": "drop"}], decisionRef=ref(ds["op-node"])))
    var("represented-without-decision", "drop", account("n.c-op", decisionRef=None))
    var("represented-decision-other-node", "drop", account("n.c-op", decisionRef=ref(ds["drop-node"])))
    var("represented-graph-node-unused", "drop", account("n.c-op", graphNodes=[{"graphId": "syn-calc-unused", "nodeId": "out"}]))
    var("input-node-not-source-input", "drop", account("n.c-out", account="computed-by-product"))
    var("claim-considered-invented", "drop", account("n.c-plc", account="claim-considered"))
    var("node-account-missing", "drop", lambda b: b["nodeAccounts"].pop(2))
    var("input-fact-missing", "drop", lambda b: b["valueFacts"].pop(2))
    var("input-fact-claims-unaccounted", "drop", facts(1, claimsConsidered=[], basis=by(ds["in-unit"])))
    var("input-fact-wire-mismatch", "drop", facts(3, wireValue="bar"))
    var("input-fact-decision-other-node", "drop", facts(2, basis=by(ds["drop-type"])))
    var("output-fact-other-input-claim", "drop", facts(5, claimsConsidered=["c.c-drop-unit", "c.c-in-unit"]))
    var("output-type-ignores-cast", "drop", facts(4, wireValue="Decimal"))
    var("loss-none-over-lossy", "drop", put("interpretationLoss", "none"))
    return out


def files():
    docs = calc_set(); s = docs["interpretation-snapshot.json"]
    ii.check_pinned(s, docs["source-bundle.json"], docs["interpretation-profile.json"])
    ds = decisions(s); v = valid(docs, ds); out = {}
    for f, doc in docs.items(): out[f"{SET_DIR}/{f}"] = raw(doc)
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    out["decisions.json"] = raw([ds[k] for k in ds])
    member = {"drop": "press-drop", "temp": "temp"}
    cases = [{"case": n, "contract": f"valid/{n}.json", "context": f"contexts/{member[n]}.json"} for n in v]
    for n, doc in v.items(): out[f"valid/{n}.json"] = raw(doc)
    for name, base, doc, extra in variants(v, ds):
        if "file" in extra: cases.append({"case": name, "contract": extra["file"], "context": f"contexts/{member[base]}.json"}); continue
        out[f"refused/{name}.json"] = raw(doc)
        cases.append({"case": name, "contract": f"refused/{name}.json", "context": f"contexts/{member[base]}.json"})
    out["cases.json"] = raw({"note": "Synthetic editor 2.4.0 generation-contract cases (graph shape). Every case uses set/ (the snapshot, bundle and profile), decisions.json, wire/manifest.json and no earlier context. Expected results are in oracle.json.",
                             "cases": cases})
    return out


def main():
    check = "--check" in sys.argv; stale = []
    for rel, data in files().items():
        p = OUT/rel
        if check:
            if not p.is_file() or p.read_bytes() != data: stale.append(rel)
        else: p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    if stale: print("stale: " + ", ".join(stale)); sys.exit(1)
    print("ok")


if __name__ == "__main__":
    main()
