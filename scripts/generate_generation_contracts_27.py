"""Synthetic fixtures for editor 2.7.0 generation contracts (claim roles, representation, unit relation).

Written by Tyr. Snapshot sets: synthetic-pio-like and synthetic-kepware-like from fixtures/solution-intake/synthetic-1.1.0
(read as they are, not copied), and a small 1.1.0 set written here, synthetic-chain-like, with two product steps after a
raw read (scale, then unit conversion) and a node that states a word order. Wire documents, 2.3.0 semantic contexts,
review decisions per set, contracts and refused variants. No product file and no interpreter output. `--check` fails
when a generated file is out of date. Expected results live in oracle.json, written separately.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
from generate_synthetic_profiles import Set

OUT = R/"fixtures/solution-intake/generation-contract-2.7.0"
SYN = "../synthetic-1.1.0"
SETS = {"pio": SYN + "/synthetic-pio-like", "kep": SYN + "/synthetic-kepware-like", "chain": "set-chain"}
raw, wpin, ref, stamp, dump = g23.raw, g23.wpin, g23.ref, g23.stamp, g23.dump
KNOWN = g23.KNOWN
URN = "urn:tyr:concept:syn-gc27."
EVIDENCE = [{"artifactId": "synthetic-gc27-notes", "locator": {"kind": "text-line", "line": 1}}]
CAST_D = {"op": "cast", "to": "Double", "overflow": "error", "rounding": "half-even"}
CAST_I = {"op": "cast", "to": "Int32", "overflow": "error", "rounding": "half-even"}
CAST_IX = {"op": "cast", "to": "Int32", "overflow": "error", "rounding": "exact"}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


# ---- the chain set ----
def chain_set():
    s = Set("synthetic-chain-like", "synthetic-chain-like", "declared-complete", 6, [("chain", "d" * 63 + "1")], 0)
    s.node("n.x-plc", "PLC1", "connection"); s.claim("c.x-plc-address", "n.x-plc", "address", "192.0.2.30")
    s.node("n.x-raw", "Line1.TempRaw"); s.edge("e.x-raw-plc", "n.x-raw", "reference", "read", "n.x-plc", field="device")
    s.claim("c.x-raw-address", "n.x-raw", "address", "40301")
    s.node("n.x-scaled", "Line1.TempK#scale", "operation", "stateless"); s.edge("e.x-scaled-raw", "n.x-scaled", "input", "read", "n.x-raw")
    s.claim("c.x-scaled-scale", "n.x-scaled", "scale", "0.1"); s.claim("c.x-scaled-unit", "n.x-scaled", "unit", "K")
    s.node("n.x-temp", "Line1.Temp"); s.edge("e.x-temp-scaled", "n.x-temp", "input", "read", "n.x-scaled")
    s.claim("c.x-temp-unit", "n.x-temp", "unit", "Cel")
    s.node("n.y-raw", "Line1.CountRaw"); s.edge("e.y-raw-plc", "n.y-raw", "reference", "read", "n.x-plc", field="device")
    s.claim("c.y-raw-address", "n.y-raw", "address", "40311")
    s.node("n.y-pair", "Line1.Count#words", "operation", "stateless"); s.edge("e.y-pair-raw", "n.y-pair", "input", "read", "n.y-raw")
    s.claim("c.y-pair-order", "n.y-pair", "wordOrder", "high-first")
    s.node("n.y-count", "Line1.Count"); s.edge("e.y-count-pair", "n.y-count", "input", "read", "n.y-pair")
    return s.documents()


def set_docs(key):
    if key == "chain": return chain_set()
    return {f"{k}.json": ii.load(OUT/SETS[key]/f"{k}.json") for k in DOCS}


# ---- wire ----
def leaf(mid, vt, unit): return {"memberId": mid, "name": mid, "semanticId": URN + mid, "description": f"Synthetic {mid}.", "valueType": vt, "unit": unit, "role": "measurement", "range": None}


SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-gc27-model", "version": "1.0.0", "members": [
    leaf("temp", "Double", KNOWN("Cel")), leaf("speed", "Double", KNOWN("rpm")), leaf("count", "Double", KNOWN("1"))]}
EQ = {"pio": "syn-gc27-pio", "kep": "syn-gc27-kep", "chain": "syn-gc27-chain"}
PRODUCT = {"pio": "synthetic-pio-like", "kep": "synthetic-kepware-like", "chain": "synthetic-chain-like"}
TARGETS = {k: {"kind": "target-instance", "schemaVersion": "2.0.0", "id": eq, "version": "1.0.0", "equipmentInstanceId": eq,
               "label": f"Synthetic {k} line (generation contract fixture)", "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}
           for k, eq in EQ.items()}


def source(sid, set_key, tag, vt, unit, stage):
    s = g23.source(sid, tag, vt, unit, stage=stage, eq=EQ[set_key])
    s["access"].update(solutionInstanceRef=f"syn-gc27-{set_key}-1", solutionName=PRODUCT[set_key]); s["evidenceRefs"] = EVIDENCE
    return s


SOURCES = {
    "p-temp": source("syn-p-temp", "pio", "Line1.Temp", "Double", KNOWN("Cel"), "already-engineered"),
    "p-temp-raw": source("syn-p-temp-raw", "pio", "Line1.TempRaw", "Int32", KNOWN("1"), "raw"),
    "p-motor": source("syn-p-motor", "pio", "Line1.Motor1.Speed", "Double", KNOWN("rpm"), "already-engineered"),
    "k-speed": source("syn-k-speed", "kep", "Ch1.Dev1.Speed", "Double", KNOWN("rpm"), "already-engineered"),
    "k-speed-raw": source("syn-k-speed-raw", "kep", "Ch1.Dev1.Speed", "Int32", KNOWN("1"), "raw"),
    "x-raw": source("syn-x-temp-raw", "chain", "Line1.TempRaw", "Int32", KNOWN("1"), "raw"),
    "y-raw": source("syn-y-count-raw", "chain", "Line1.CountRaw", "Int32", KNOWN("1"), "raw"),
}


def src(k): return {"kind": "source", "sourceRef": {"id": SOURCES[k]["id"], "version": "1.0.0"}}
def nref(nid): return {"kind": "node", "nodeId": nid}
def node(nid, op, inputs, vt="Decimal", unit="Cel", **extra): return {"nodeId": nid, "op": op, "inputs": inputs, "valueType": vt, "unit": KNOWN(unit), "evidenceRefs": EVIDENCE, **extra}
def graph(gid, set_key, nodes): return {"kind": "value-graph", "schemaVersion": "2.17.0", "id": gid, "version": "1.0.0", "equipmentInstanceId": EQ[set_key], "nodes": nodes}


GRAPHS = {
    "p-temp": graph("syn-gc27-p-temp", "pio", [node("temp", "linear", {"value": src("p-temp-raw")}, factor="0.1", offset="0")]),
    "k-speed": graph("syn-gc27-k-speed", "kep", [node("speed", "linear", {"value": src("k-speed-raw")}, unit="rpm", factor="0.375", offset="0")]),
    "x-temp": graph("syn-gc27-x-temp", "chain", [node("kelvin", "linear", {"value": src("x-raw")}, unit="K", factor="0.1", offset="0"),
                                                 node("temp", "unit-convert", {"value": nref("kelvin")}, **{"from": "K", "to": "Cel"})]),
    "x-swapped": graph("syn-gc27-x-swapped", "chain", [node("celsius", "unit-convert", {"value": src("x-raw")}, **{"from": "K", "to": "Cel"}),
                                                       node("temp", "linear", {"value": nref("celsius")}, factor="0.1", offset="0")]),
    "x-coef": graph("syn-gc27-x-coef", "chain", [node("kelvin", "linear", {"value": src("x-raw")}, unit="K", factor="0.01", offset="0"),
                                                 node("temp", "unit-convert", {"value": nref("kelvin")}, **{"from": "K", "to": "Cel"})]),
    "y-count": graph("syn-gc27-y-count", "chain", [node("count", "identity", {"value": src("y-raw")}, vt="Int32", unit="1")]),
}


def mapping(mid, value, member, unit, transform):
    return {"mappingId": mid, "valueRef": value, "memberPath": [{"kind": "member", "memberId": member}], "transform": list(transform),
            "outputUnit": KNOWN(unit), "invalidValuePolicy": "bad-quality", "evidenceRefs": EVIDENCE, "temporalPolicy": g23.TEMPORAL}


def gval(k, nid): return {"kind": "graph", "graphRef": {"id": GRAPHS[k]["id"], "version": "1.0.0"}, "nodeId": nid}


def mapping_set(set_key, mappings):
    return {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": f"syn-gc27-{set_key}-mapping", "version": "1.0.0", "equipmentInstanceId": EQ[set_key],
            "targetInstanceRef": {"id": EQ[set_key], "version": "1.0.0"}, "mappings": mappings}


MAPPING_SETS = {
    "pio": mapping_set("pio", [mapping("temp", src("p-temp"), "temp", "Cel", ()), mapping("temp-raw", gval("p-temp", "temp"), "temp", "Cel", (CAST_D,)),
                               mapping("motor", src("p-motor"), "speed", "rpm", ())]),
    "kep": mapping_set("kep", [mapping("speed", src("k-speed"), "speed", "rpm", ()), mapping("speed-raw", gval("k-speed", "speed"), "speed", "rpm", (CAST_D,))]),
    "chain": mapping_set("chain", [mapping("temp", gval("x-temp", "temp"), "temp", "Cel", (CAST_D,)), mapping("temp-int", gval("x-temp", "temp"), "temp", "Cel", (CAST_I,)),
                                   mapping("temp-int-exact", gval("x-temp", "temp"), "temp", "Cel", (CAST_IX,)),
                                   mapping("temp-swapped", gval("x-swapped", "temp"), "temp", "Cel", (CAST_D,)),
                                   mapping("temp-coef", gval("x-coef", "temp"), "temp", "Cel", (CAST_D,)),
                                   mapping("count", gval("y-count", "count"), "count", "1", (CAST_D,))]),
}
WIRE = {"semantic.json": SEMANTIC, **{f"target-{k}.json": v for k, v in TARGETS.items()}, **{f"mapping-set-{k}.json": v for k, v in MAPPING_SETS.items()},
        **{f"source-{k}.json": v for k, v in SOURCES.items()}, **{f"graph-{k}.json": v for k, v in GRAPHS.items()}}


# ---- contexts and decisions ----
def context(member, definition):
    c = g23.context(member, definition)
    c["body"]["semanticDefinition"] = wpin(SEMANTIC); c["id"] = f"synthetic/gc27/context-{member}"
    return stamp(c)


CONTEXTS = {"temp": context("temp", "Temperature of the line."), "speed": context("speed", "Rotational speed of the motor."),
            "count": context("count", "Count of finished parts.")}
DECISIONS = {
    "pio": [("temp-facts", "node", "n.p-l1-temp", "Line1.Temp is read as Double in Cel."),
            ("raw-facts", "node", "n.p-l1-raw", "Line1.TempRaw is a raw Int32 count without unit."),
            ("temp-node", "node", "n.p-l1-temp", "Line1.Temp is TempRaw times 0.1; the graph's linear node carries the scale."),
            ("temp-fit", "node", "n.p-l1-temp", "Line1.Temp is the line temperature the context describes."),
            ("motor-facts", "node", "n.p-m1-speed", "Line1.Motor1.Speed is read as Double in rpm; 1/min and rpm name the same unit here."),
            ("motor-fit", "node", "n.p-m1-speed", "Motor1.Speed is the motor speed the context describes.")],
    "kep": [("speed-facts", "node", "n.k-d1-speed", "Ch1.Dev1.Speed is read as Double in rpm."),
            ("speed-fit", "node", "n.k-d1-speed", "Dev1.Speed is the motor speed the context describes."),
            ("scaling-role", "claim", "c.k-d1-speed-scale", "The scaling claim states how the product scales the register: a scale."),
            ("driver-role", "claim", "c.k-ch1-driver", "The driver claim names the channel driver; it takes no part in the value."),
            ("speed-node", "node", "n.k-d1-speed", "Dev1.Speed is the register scaled by 0.375; the graph's linear node carries it.")],
    "chain": [("raw-facts", "node", "n.x-raw", "Line1.TempRaw is a raw Int32 count without unit."),
              ("temp-facts", "node", "n.x-temp", "Line1.Temp is published as Double in Cel."),
              ("scaled-node", "node", "n.x-scaled", "The scale step is TempRaw times 0.1 in K; the graph's linear node carries it."),
              ("temp-node", "node", "n.x-temp", "Line1.Temp converts K to Cel; the graph's unit-convert node carries it."),
              ("temp-fit", "node", "n.x-temp", "Line1.Temp is the line temperature the context describes."),
              ("count-raw-facts", "node", "n.y-raw", "Line1.CountRaw is a raw Int32 count."),
              ("count-facts", "node", "n.y-count", "Line1.Count is published as Double."),
              ("count-node", "node", "n.y-count", "Line1.Count is the combined words; the graph's identity node stands for it."),
              ("pair-node", "node", "n.y-pair", "The word step combines two registers; the graph's identity node stands for it."),
              ("order-role", "claim", "c.y-pair-order", "The word-order claim states how the product combines the registers: a structure."),
              ("count-fit", "node", "n.y-count", "Line1.Count is the part count the context describes.")],
}


def decisions(set_key, snapshot):
    out, previous = {}, None
    for i, (name, kind, tid, reason) in enumerate(DECISIONS[set_key]):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/gc27/{set_key}-decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": kind, "id": tid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-a", "reason": reason, "decidedAt": f"2026-12-18T12:00:{i:02d}Z", "previousDecisionDigest": previous,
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
    if gnodes: x["graphNodes"] = [{"graphId": GRAPHS[gk]["id"], "nodeId": ni} for gk, ni in gnodes]
    if d: x["decisionRef"] = ref(d)
    return x


def role(cid, r, why, d=None):
    x = {"claimId": cid, "role": r, "reason": why}
    if d: x["decisionRef"] = ref(d)
    return x


def contract(name, set_key, docs, endpoint, member, mapping_id, shape, source_keys, graph_keys, bindings, facts, accounts, roles, fit, loss):
    s, b, p = (docs[f"{k}.json"] for k in DOCS)
    nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[member]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": shape, "sources": [wpin(SOURCES[k]) for k in source_keys], "graphs": [wpin(GRAPHS[k]) for k in graph_keys],
                         "semanticDefinition": wpin(SEMANTIC), "targetInstance": wpin(TARGETS[set_key]), "mappingSet": wpin(MAPPING_SETS[set_key]),
                         "mappingId": mapping_id, "memberPath": [{"kind": "member", "memberId": member}]},
            "inputBindings": [{"sourceId": SOURCES[k]["id"], "nativeNodeId": n} for k, n in bindings],
            "valueFacts": facts, "nodeAccounts": accounts, "claimAccounts": roles, "containedNodes": [], "inboundWrites": [], "policies": g23.FULL_POLICIES,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.7.0", "id": f"synthetic/gc27/contract-{name}", "version": "1.0.0", "body": body})


def four(k, vt_in, unit_in, vt_out, unit_out, ins, outs):
    """The four value facts of a one-input contract: (claims considered, basis) for input type, input unit, output type, output unit."""
    return [fact(inp(k), "valueType", vt_in, *ins[0]), fact(inp(k), "unit", unit_in, *ins[1]), fact(OUT_T, "valueType", vt_out, *outs[0]), fact(OUT_T, "unit", unit_out, *outs[1])]


def cases(all_docs, ds):
    P, K, C = ds["pio"], ds["kep"], ds["chain"]
    v = {}
    # pio: Line1.Temp read as the product publishes it; the scale claim on the read node.
    d = by(P["temp-facts"])
    v["p-temp"] = ("pio", contract("p-temp", "pio", all_docs["pio"], "n.p-l1-temp", "temp", "temp", "source", ["p-temp"], [], [("p-temp", "n.p-l1-temp")],
                   four("p-temp", "Double", "Cel", "Double", "Cel", [([], d), ([], d)], [([], d), ([], d)]),
                   [acct("n.p-l1-temp", "source-input", "read as Line1.Temp, already scaled by the product"),
                    acct("n.p-l1-raw", "computed-by-product", "the product scales the raw register"),
                    acct("n.p-plc1", "computed-by-product", "the product reads the PLC")],
                   [role("c.p-l1-temp-scale", "scale", "the product's scale of Line1.Temp"), role("c.p-l1-raw-address", "address", "register address"),
                    role("c.p-plc1-address", "address", "PLC address")],
                   {"status": "confirmed", "decisionRef": ref(P["temp-fit"])}, "none"))
    # pio: TempRaw read raw, the graph carries the scale.
    dr = by(P["raw-facts"])
    v["p-temp-raw"] = ("pio", contract("p-temp-raw", "pio", all_docs["pio"], "n.p-l1-temp", "temp", "temp-raw", "graph", ["p-temp-raw"], ["p-temp"], [("p-temp-raw", "n.p-l1-raw")],
                       four("p-temp-raw", "Int32", "1", "Double", "Cel", [([], dr), ([], dr)], [([], d), ([], d)]),
                       [acct("n.p-l1-temp", "represented-by-graph", "the linear node is the scale", [("p-temp", "temp")], P["temp-node"]),
                        acct("n.p-l1-raw", "source-input", "read as Line1.TempRaw"), acct("n.p-plc1", "computed-by-product", "the product reads the PLC")],
                       [role("c.p-l1-temp-scale", "scale", "the product's scale of Line1.Temp"), role("c.p-l1-raw-address", "address", "register address"),
                        role("c.p-plc1-address", "address", "PLC address")],
                       {"status": "confirmed", "decisionRef": ref(P["temp-fit"])}, "lossy"))
    # pio: Motor1.Speed, whose unit claims say rpm (template) and 1/min (override).
    dm = by(P["motor-facts"])
    v["p-motor"] = ("pio", contract("p-motor", "pio", all_docs["pio"], "n.p-m1-speed", "speed", "motor", "source", ["p-motor"], [], [("p-motor", "n.p-m1-speed")],
                    four("p-motor", "Double", "rpm", "Double", "rpm", [([], dm), (["c.p-m1-override", "c.p-tpl-unit"], dm)], [([], dm), ([], dm)]),
                    [acct("n.p-m1-speed", "source-input", "read as Line1.Motor1.Speed"), acct("n.p-tpl", "computed-by-product", "the template gives the unit"),
                     acct("n.p-m1-raw", "computed-by-product", "the product reads the register"), acct("n.p-plc1", "computed-by-product", "the product reads the PLC"),
                     acct("n.p-deadband", "computed-by-product", "the product applies the deadband"),
                     acct("n.p-m1-override", "computed-by-product", "the product applies the unit override")],
                    [role("c.p-m1-override", "unit", "unit override"), role("c.p-tpl-unit", "unit", "template unit"), role("c.p-m1-raw-address", "address", "register address"),
                     role("c.p-plc1-address", "address", "PLC address"), role("c.p-deadband", "other", "deadband of the policy")],
                    {"status": "confirmed", "decisionRef": ref(P["motor-fit"])}, "unknown"))
    # kepware: Dev1.Speed read as published; its scale claim is written under the field `scaling`.
    dk = by(K["speed-facts"])
    kroles = [role("c.k-d1-speed-scale", "scale", "the product's scaling of Dev1.Speed", K["scaling-role"]),
              role("c.k-d1-speed-address", "address", "register address"), role("c.k-d1-speed-state", "state", "stateless tag"),
              role("c.k-ch1-driver", "other", "channel driver", K["driver-role"])]
    kaccts = [acct("n.k-d1-speed", "source-input", "read as Ch1.Dev1.Speed"), acct("n.k-dev1", "computed-by-product", "the device the product reads"),
              acct("n.k-ch1", "computed-by-product", "the channel the product reads")]
    v["k-speed"] = ("kep", contract("k-speed", "kep", all_docs["kep"], "n.k-d1-speed", "speed", "speed", "source", ["k-speed"], [], [("k-speed", "n.k-d1-speed")],
                    four("k-speed", "Double", "rpm", "Double", "rpm", [([], dk), ([], dk)], [([], dk), ([], dk)]), kaccts, kroles,
                    {"status": "confirmed", "decisionRef": ref(K["speed-fit"])}, "none"))
    # chain: TempRaw read raw; the graph scales (K) and converts (Cel) in the product's order.
    dx, dt = by(C["raw-facts"]), by(C["temp-facts"])
    xaccts = [acct("n.x-temp", "represented-by-graph", "the unit-convert node is the conversion", [("x-temp", "temp")], C["temp-node"]),
              acct("n.x-scaled", "represented-by-graph", "the linear node is the scale", [("x-temp", "kelvin")], C["scaled-node"]),
              acct("n.x-raw", "source-input", "read as Line1.TempRaw"), acct("n.x-plc", "computed-by-product", "the product reads the PLC")]
    xroles = [role("c.x-temp-unit", "unit", "published unit"), role("c.x-scaled-scale", "scale", "scale step"), role("c.x-scaled-unit", "unit", "unit after the scale step"),
              role("c.x-scaled-state", "state", "stateless step"), role("c.x-raw-address", "address", "register address"), role("c.x-plc-address", "address", "PLC address")]
    xfacts = lambda out_t="Double": four("x-raw", "Int32", "1", out_t, "Cel", [([], dx), ([], dx)], [([], dt), (["c.x-scaled-unit", "c.x-temp-unit"], dt)])
    xfit = {"status": "confirmed", "decisionRef": ref(C["temp-fit"])}
    x = lambda name, mid, graph_key, accts=xaccts, roles=xroles, out_t="Double", loss="lossy": ("chain", contract(
        name, "chain", all_docs["chain"], "n.x-temp", "temp", mid, "graph", ["x-raw"], [graph_key], [("x-raw", "n.x-raw")], xfacts(out_t), accts, roles, xfit, loss))
    v["x-temp"] = x("x-temp", "temp", "x-temp")
    v["x-temp-int"] = x("x-temp-int", "temp-int", "x-temp", out_t="Int32")
    v["x-temp-int-exact"] = x("x-temp-int-exact", "temp-int-exact", "x-temp", out_t="Int32", loss="unknown")
    v["x-coefficient"] = x("x-coefficient", "temp-coef", "x-coef",
                           accts=[dict(a, graphNodes=[{"graphId": GRAPHS["x-coef"]["id"], "nodeId": g["nodeId"]} for g in a["graphNodes"]]) if "graphNodes" in a else a for a in xaccts])
    # chain: a word-combining step that the graph cannot carry, left out.
    dy, dc = by(C["count-raw-facts"]), by(C["count-facts"])
    yroles = [role("c.y-pair-order", "structure", "word order of the combining step", C["order-role"]), role("c.y-pair-state", "state", "stateless step"),
              role("c.y-raw-address", "address", "register address"), role("c.x-plc-address", "address", "PLC address")]
    yaccts = [acct("n.y-count", "represented-by-graph", "the identity node stands for the count", [("y-count", "count")], C["count-node"]),
              acct("n.y-pair", "not-represented", "the graph does not combine words"), acct("n.y-raw", "source-input", "read as Line1.CountRaw"),
              acct("n.x-plc", "computed-by-product", "the product reads the PLC")]
    v["y-count"] = ("chain", contract("y-count", "chain", all_docs["chain"], "n.y-count", "count", "count", "graph", ["y-raw"], ["y-count"], [("y-raw", "n.y-raw")],
                    four("y-raw", "Int32", "1", "Double", "1", [([], dy), ([], dy)], [([], dc), ([], dc)]), yaccts, yroles,
                    {"status": "confirmed", "decisionRef": ref(C["count-fit"])}, "unsupported"))
    return v


VALID = ("p-temp", "p-temp-raw", "p-motor", "k-speed", "x-temp", "x-temp-int", "x-temp-int-exact", "x-coefficient", "y-count")


def variants(v, ds):
    out = []
    K, C = ds["kep"], ds["chain"]

    def var(name, base, change, set_key=None):
        s, d = v[base]; d = copy.deepcopy(d); d.pop("digest"); change(d["body"]); out.append((name, set_key or s, stamp(d)))

    def roles(f):
        def g(b): f({x["claimId"]: x for x in b["claimAccounts"]}, b)
        return g

    out.append(("version-2-4-0", "chain", None))
    # kepware: the register read raw with a linear step on top of the product's scaling.
    def raw_read(b):
        a = b["assembly"]; a.update(shape="graph", sources=[wpin(SOURCES["k-speed-raw"])], graphs=[wpin(GRAPHS["k-speed"])], mappingId="speed-raw")
        b["inputBindings"] = [{"sourceId": SOURCES["k-speed-raw"]["id"], "nativeNodeId": "n.k-d1-speed"}]
        for f in b["valueFacts"]:
            if f["target"]["kind"] == "input": f["target"]["sourceId"] = SOURCES["k-speed-raw"]["id"]; f["wireValue"] = {"valueType": "Int32", "unit": "1"}[f["field"]]
    var("kep-scaling-applied-twice", "k-speed", raw_read)
    var("kep-scaling-unaccounted", "k-speed", lambda b: b.update(claimAccounts=[x for x in b["claimAccounts"] if x["claimId"] != "c.k-d1-speed-scale"]))
    var("kep-scaling-scale-undecided", "k-speed", roles(lambda r, b: r["c.k-d1-speed-scale"].pop("decisionRef")))
    var("kep-scaling-wrong-decision", "k-speed", roles(lambda r, b: r["c.k-d1-speed-scale"].update(decisionRef=ref(K["speed-facts"]))))
    var("pio-scale-as-other", "p-temp-raw", roles(lambda r, b: r["c.p-l1-temp-scale"].update(role="other")))
    var("pio-address-with-decision", "p-temp", roles(lambda r, b: r["c.p-l1-raw-address"].update(decisionRef=ref(ds["pio"]["raw-facts"]))))
    var("chain-order-swapped", "x-temp", lambda b: (b["assembly"].update(graphs=[wpin(GRAPHS["x-swapped"])], mappingId="temp-swapped"),
        b.update(nodeAccounts=[acct("n.x-temp", "represented-by-graph", "the unit-convert node is the conversion", [("x-swapped", "celsius")], C["temp-node"]),
                               acct("n.x-scaled", "represented-by-graph", "the linear node is the scale", [("x-swapped", "temp")], C["scaled-node"]),
                               acct("n.x-raw", "source-input", "read as Line1.TempRaw"), acct("n.x-plc", "computed-by-product", "the product reads the PLC")])))
    var("chain-loss-none", "x-temp", lambda b: b.update(interpretationLoss="none"))
    var("chain-structure-represented", "y-count", lambda b: next(a for a in b["nodeAccounts"] if a["nodeId"] == "n.y-pair").update(
        account="represented-by-graph", reason="the identity node stands for the words", graphNodes=[{"graphId": GRAPHS["y-count"]["id"], "nodeId": "count"}], decisionRef=ref(C["pair-node"])))
    var("shape-mismatch", "p-temp", lambda b: b["assembly"].update(shape="graph"))
    return out


# Variants that keep a pass with a different result are listed as valid-like cases.
ALSO_VALID = ("kep-scaling-as-other",)


def files():
    out, all_docs, ds = {}, {}, {}
    for k in SETS:
        all_docs[k] = set_docs(k); ds[k] = decisions(k, all_docs[k]["interpretation-snapshot.json"])
    for name, doc in all_docs["chain"].items(): out[f"set-chain/{name}"] = raw(doc)
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    for k in SETS: out[f"decisions-{k}.json"] = raw(list(ds[k].values()))
    v = cases(all_docs, ds); rows = []
    member = lambda d: d["body"]["assembly"]["memberPath"][0]["memberId"]
    row = lambda name, s, path, d: {"case": name, "set": SETS[s], "decisions": f"decisions-{s}.json", "contract": path, "context": f"contexts/{member(d)}.json"}
    for n in VALID:
        s, d = v[n]; out[f"valid/{n}.json"] = raw(d); rows.append(row(n, s, f"valid/{n}.json", d))
    # A reviewer may leave the scaling claim unconfirmed as `other`: the scale checks then do not see it, and the value is conditional.
    s, d = v["k-speed"]; d = copy.deepcopy(d); d.pop("digest")
    for x in d["body"]["claimAccounts"]:
        if x["claimId"] == "c.k-d1-speed-scale": x.update(role="other", reason="left unconfirmed"); x.pop("decisionRef")
    d["body"]["interpretationLoss"] = "unknown"; d["id"] = "synthetic/gc27/contract-kep-scaling-as-other"; stamp(d)
    out["valid/kep-scaling-as-other.json"] = raw(d); rows.append(row("kep-scaling-as-other", "kep", "valid/kep-scaling-as-other.json", d))
    for name, s, doc in variants(v, ds):
        if doc is None:
            rows.append({"case": name, "set": "../generation-contract-2.4.0/set", "decisions": "../generation-contract-2.4.0/decisions.json",
                         "contract": "../generation-contract-2.4.0/valid/temp.json", "context": "../generation-contract-2.4.0/contexts/temp.json"}); continue
        out[f"refused/{name}.json"] = raw(doc); rows.append(row(name, s, f"refused/{name}.json", doc))
    out["cases.json"] = raw({"note": "Synthetic editor 2.7.0 generation-contract cases. Each case names its snapshot set, its review decisions and its context; "
                             "every case uses wire/manifest.json and no earlier context. Expected results are in oracle.json.", "cases": rows})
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
