"""Synthetic fixtures for editor 2.11.0 generation contracts (fixtures/solution-intake/generation-contract-2.11.0).

Written by Tyr. One 1.1.0 snapshot set, synthetic-structure-raw, in which the product joins two 16-bit registers into a
count, publishes element 2 of an array, publishes a recipe whose two members sit at addresses far apart, and scales a raw
temperature register. Wire documents read the registers directly (synthetic MELSEC-style D registers), 2.3.0 semantic
contexts, review decisions, editor 2.11.0 contracts and refused variants. No product file and no interpreter output.
`--check` fails when a generated file is out of date. Expected results live in oracle.json, written separately.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
from generate_synthetic_profiles import Set

OUT = R/"fixtures/solution-intake/generation-contract-2.11.0"
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
raw, wpin, ref, stamp, KNOWN = g23.raw, g23.wpin, g23.ref, g23.stamp, g23.KNOWN
NA = {"status": "not-applicable"}
NAME = "synthetic-structure-raw"
URN = "urn:tyr:concept:syn-g211."
EVIDENCE = [{"artifactId": "synthetic-g211-notes", "locator": {"kind": "text-line", "line": 1}}]
EQ = "syn-g211-press2"
CAST_D = {"op": "cast", "to": "Double", "overflow": "error", "rounding": "half-even"}


# ---- the snapshot set ----
def snapshot_set():
    s = Set(NAME, NAME, "declared-complete", 6, [("structure-raw", "d" * 63 + "1")], 0)
    s.node("n.r-plc", "PLC2", "connection"); s.claim("c.r-plc-address", "n.r-plc", "address", "192.0.2.60")

    def register(nid, native, addr, dtype):
        s.node(nid, native); s.edge("e." + nid[2:] + "-plc", nid, "reference", "read", "n.r-plc", field="device")
        s.claim("c." + nid[2:] + "-address", nid, "address", addr); s.claim("c." + nid[2:] + "-type", nid, "dataType", dtype)
    for nid, native, addr, word in (("n.r-low", "Press2.Count.Low", "D700", "low"), ("n.r-high", "Press2.Count.High", "D701", "high")):
        register(nid, native, addr, "UInt16"); s.claim("c." + nid[2:] + "-word", nid, "wordRole", word)
    s.node("n.r-join", "Press2.Count#join", "operation", "stateless")
    s.edge("e.r-join-low", "n.r-join", "input", "read", "n.r-low", field="low"); s.edge("e.r-join-high", "n.r-join", "input", "read", "n.r-high", field="high")
    s.claim("c.r-join-order", "n.r-join", "wordOrder", "low-word-first")
    s.node("n.r-count", "Press2.Count"); s.edge("e.r-count-join", "n.r-count", "input", "read", "n.r-join"); s.claim("c.r-count-type", "n.r-count", "dataType", "UInt32")
    register("n.r-arr", "Press2.Slots", "D800", "UInt16")
    s.claim("c.r-arr-lower", "n.r-arr", "lowerBound", "1"); s.claim("c.r-arr-length", "n.r-arr", "length", "4")
    s.node("n.r-arr-e2", "Press2.Slots[2]"); s.edge("e.r-arr-e2-arr", "n.r-arr-e2", "reference", "read", "n.r-arr", field="array")
    s.claim("c.r-arr-e2-index", "n.r-arr-e2", "index", "2")
    register("n.r-obj-a", "Press2.Recipe.A", "D1000", "Int16"); register("n.r-obj-b", "Press2.Recipe.B", "D5000", "Int16")
    register("n.r-temp-raw", "Press2.TempRaw", "D900", "Int16")
    s.node("n.r-temp", "Press2.Temp"); s.edge("e.r-temp-raw", "n.r-temp", "input", "read", "n.r-temp-raw")
    s.claim("c.r-temp-scale", "n.r-temp", "scale", "0.1"); s.claim("c.r-temp-unit", "n.r-temp", "unit", "Cel")
    return s.documents()


# ---- wire ----
def leaf(mid, unit="1"): return {"memberId": mid, "name": mid, "semanticId": URN + mid, "description": f"Synthetic {mid}.", "valueType": "Double", "unit": KNOWN(unit), "role": "measurement", "range": None}


SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-g211-press", "version": "1.0.0", "members": [
    leaf("count"), leaf("temp", "Cel"),
    {"memberId": "recipe", "name": "recipe", "semanticId": URN + "recipe", "description": "Synthetic recipe object.", "valueType": "Structure", "members": [leaf("a"), leaf("b")]},
    {"memberId": "slots", "name": "slots", "semanticId": URN + "slots", "description": "Synthetic slot array.", "valueType": "StructureArray", "shape": [4], "lowerBounds": [1],
     "members": [leaf("value")]}]}
TARGET = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": EQ, "version": "1.0.0", "equipmentInstanceId": EQ, "label": "Synthetic press 2 (raw structure fixture)",
          "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}


def plc(key, index, vt, unit, stage="raw", array=None):
    s = {"kind": "source-definition", "schemaVersion": "2.7.0", "id": f"syn-g211-{key}", "version": "1.0.0", "equipmentInstanceId": EQ,
         "connectionProfileRef": "syn-g211-melsec", "accessProfileRef": "melsec-device-v1", "status": "ready", "rawAddressText": f"D{index}", "addressRadix": 10,
         "access": {"kind": "device-register", "deviceArea": "D", "addressIndex": index, "addressUnit": "word16", "wordCount": 1, "bitOffset": None},
         "rawRepresentation": {"mode": "bytes", "valueType": vt, "byteOrder": "little", "wordOrder": "low-first"}, "inputStage": stage, "unit": unit,
         "evidenceRefs": EVIDENCE, "viewOf": None, "sourceKind": "plc", "accessMode": "read"}
    if array: s["fixedArray"] = array
    return s


SLOTS = {"shape": [4], "lowerBounds": [1], "strides": [1], "strideUnit": "word16", "range": {"start": 800, "endExclusive": 804}}
SOURCES = {"low": plc("low", 700, "UInt16", NA), "high": plc("high", 701, "UInt16", NA),
           "low-count": plc("low-count", 700, "UInt16", KNOWN("1")), "high-count": plc("high-count", 701, "UInt16", KNOWN("1")),
           "arr": plc("arr", 800, "UInt16", KNOWN("1"), array=SLOTS),
           "a": plc("a", 1000, "Int16", KNOWN("1"), "already-engineered"), "b": plc("b", 5000, "Int16", KNOWN("1"), "already-engineered"),
           "temp": plc("temp", 900, "Int16", KNOWN("Cel")), "temp-count": plc("temp-count", 900, "Int16", KNOWN("1"))}


def src(k): return {"kind": "source", "sourceRef": {"id": SOURCES[k]["id"], "version": "1.0.0"}}
def gnode(nid, op, inputs, vt="Decimal", unit="1", **extra): return {"nodeId": nid, "op": op, "inputs": inputs, "valueType": vt, "unit": KNOWN(unit), "evidenceRefs": EVIDENCE, **extra}
def graph(gid, nodes): return {"kind": "value-graph", "schemaVersion": "2.17.0", "id": f"syn-g211-{gid}", "version": "1.0.0", "equipmentInstanceId": EQ, "nodes": nodes}


GRAPHS = {
    "count": graph("count", [gnode("count", "decode-u32-words", {"low": src("low"), "high": src("high")}, vt="UInt32")]),
    "count-units": graph("count-units", [gnode("count", "decode-u32-words", {"low": src("low-count"), "high": src("high-count")}, vt="UInt32")]),
    "element": graph("element", [gnode("value", "array-element", {"value": src("arr")}, vt="UInt16", indices=[2])]),
    "temp": graph("temp", [gnode("temp", "linear", {"value": src("temp")}, unit="Cel", factor="0.1", offset="0")]),
    "temp-count": graph("temp-count", [gnode("temp", "linear", {"value": src("temp-count")}, unit="Cel", factor="0.1", offset="0")]),
}


def mapping(mid, value, path, unit="1"):
    return {"mappingId": mid, "valueRef": value, "memberPath": path, "transform": [CAST_D], "outputUnit": KNOWN(unit), "invalidValuePolicy": "bad-quality",
            "evidenceRefs": EVIDENCE, "temporalPolicy": g23.TEMPORAL}


def gval(k, n): return {"kind": "graph", "graphRef": {"id": GRAPHS[k]["id"], "version": "1.0.0"}, "nodeId": n}


P_COUNT, P_TEMP = [{"kind": "member", "memberId": "count"}], [{"kind": "member", "memberId": "temp"}]
P_A = [{"kind": "member", "memberId": "recipe"}, {"kind": "member", "memberId": "a"}]
P_B = [{"kind": "member", "memberId": "recipe"}, {"kind": "member", "memberId": "b"}]
P_E2 = [{"kind": "member", "memberId": "slots"}, {"kind": "index", "indices": [2]}, {"kind": "member", "memberId": "value"}]
MAPPING_SET = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-g211-mapping", "version": "1.0.0", "equipmentInstanceId": EQ,
               "targetInstanceRef": {"id": EQ, "version": "1.0.0"}, "mappings": [
                   mapping("count", gval("count", "count"), P_COUNT), mapping("count-units", gval("count-units", "count"), P_COUNT),
                   mapping("e2", gval("element", "value"), P_E2), mapping("a", src("a"), P_A), mapping("b", src("b"), P_B),
                   mapping("temp", gval("temp", "temp"), P_TEMP, "Cel"), mapping("temp-count", gval("temp-count", "temp"), P_TEMP, "Cel")]}
WIRE = {"semantic.json": SEMANTIC, "target.json": TARGET, "mapping-set.json": MAPPING_SET, **{f"source-{k}.json": v for k, v in SOURCES.items()},
        **{f"graph-{k}.json": v for k, v in GRAPHS.items()}}


# ---- contexts and decisions ----
def context(name, path, definition):
    c = g23.context(name, definition)
    c["body"]["semanticDefinition"] = wpin(SEMANTIC); c["body"]["memberPath"] = path; c["id"] = f"synthetic/g211/context-{name}"
    return stamp(c)


CONTEXTS = {"count": context("count", P_COUNT, "Parts pressed since the counter was last reset."),
            "e2": context("e2", P_E2, "Value held in slot 2 of the press."),
            "a": context("a", P_A, "First parameter of the active recipe."), "b": context("b", P_B, "Second parameter of the active recipe."),
            "temp": context("temp", P_TEMP, "Press temperature.")}
DECISIONS = [
    ("low-address", "node", "n.r-low", "Register D700 is the register the address claim of Press2.Count.Low names."),
    ("high-address", "node", "n.r-high", "Register D701 is the register the address claim of Press2.Count.High names."),
    ("low-word", "node", "n.r-low", "Press2.Count.Low is the low word of the count."),
    ("high-word", "node", "n.r-high", "Press2.Count.High is the high word of the count."),
    ("low-unit", "node", "n.r-low", "Press2.Count.Low is a raw word without a unit."),
    ("high-unit", "node", "n.r-high", "Press2.Count.High is a raw word without a unit."),
    ("count-facts", "node", "n.r-count", "Press2.Count is read as Double without a unit."),
    ("count-fit", "node", "n.r-count", "Press2.Count is the pressed-part count the context describes."),
    ("count-node", "node", "n.r-count", "Press2.Count is the joined words; the graph's decode node stands for it."),
    ("join-node", "node", "n.r-join", "The joining step reads both words; the graph's decode node stands for it."),
    ("low-role", "claim", "c.r-low-word", "The word-role claim says which word this register is: a structure."),
    ("high-role", "claim", "c.r-high-word", "The word-role claim says which word this register is: a structure."),
    ("order-role", "claim", "c.r-join-order", "The word-order claim states how the words are joined: a structure."),
    ("arr-address", "node", "n.r-arr", "Registers D800 to D803 are the array the address claim of Press2.Slots names."),
    ("arr-unit", "node", "n.r-arr", "The slots are counts without a unit."),
    ("e2-element", "node", "n.r-arr-e2", "Press2.Slots[2] is element 2 of the array read from D800, whose lower bound is 1."),
    ("e2-facts", "node", "n.r-arr-e2", "Press2.Slots[2] is read as Double without a unit."),
    ("e2-fit", "node", "n.r-arr-e2", "Slot 2 is the slot value the context describes."),
    ("e2-node", "node", "n.r-arr-e2", "The graph's element node stands for Press2.Slots[2]."),
    ("lower-role", "claim", "c.r-arr-lower", "The lower-bound claim states where the array starts: a structure."),
    ("length-role", "claim", "c.r-arr-length", "The length claim states how many slots there are: a structure."),
    ("index-role", "claim", "c.r-arr-e2-index", "The index claim says which slot this is: a structure."),
    ("a-address", "node", "n.r-obj-a", "Register D1000 is the register the address claim of Press2.Recipe.A names."),
    ("a-facts", "node", "n.r-obj-a", "Press2.Recipe.A is an engineered value without a unit, read as Double."),
    ("a-fit", "node", "n.r-obj-a", "Recipe.A is the recipe parameter the context describes."),
    ("b-address", "node", "n.r-obj-b", "Register D5000 is the register the address claim of Press2.Recipe.B names."),
    ("b-facts", "node", "n.r-obj-b", "Press2.Recipe.B is an engineered value without a unit, read as Double."),
    ("b-fit", "node", "n.r-obj-b", "Recipe.B is the recipe parameter the context describes."),
    ("temp-address", "node", "n.r-temp-raw", "Register D900 is the register the address claim of Press2.TempRaw names."),
    ("temp-raw-unit", "node", "n.r-temp-raw", "Press2.TempRaw holds tenths of a degree Celsius: after its scale step the unit is Cel."),
    ("temp-raw-count", "node", "n.r-temp-raw", "Press2.TempRaw is a raw count without a unit."),
    ("temp-facts", "node", "n.r-temp", "Press2.Temp is read as Double."),
    ("temp-fit", "node", "n.r-temp", "Press2.Temp is the press temperature the context describes."),
    ("temp-node", "node", "n.r-temp", "Press2.Temp is the scaled raw value; the graph's linear node stands for it."),
]


def decisions(snapshot):
    out, previous = {}, None
    for i, (name, kind, tid, reason) in enumerate(DECISIONS):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/g211/decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": kind, "id": tid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-c", "reason": reason, "decidedAt": f"2026-12-19T10:00:{i:02d}Z", "previousDecisionDigest": previous,
                            "evidenceRefs": ["synthetic press 2 notes"]}})
        out[name] = d; previous = d["digest"]
    return out


# ---- contracts ----
def by(d): return {"decisionRef": ref(d)}
def fact(target, field, value, basis, considered=()): return {"target": target, "field": field, "wireValue": value, "claimsConsidered": list(considered), "basis": basis}
def inp(k): return {"kind": "input", "sourceId": SOURCES[k]["id"]}
def claimed(*ids): return {"claimIds": list(ids)}
OUT_T = {"kind": "output"}


def acct(n, a, why, d=None, gnodes=()):
    x = {"nodeId": n, "account": a, "reason": why}
    if gnodes: x["graphNodes"] = [{"graphId": GRAPHS[g]["id"], "nodeId": ni} for g, ni in gnodes]
    if d: x["decisionRef"] = ref(d)
    return x


def role(cid, r, why="as stated", d=None):
    x = {"claimId": cid, "role": r, "reason": why}
    if d: x["decisionRef"] = ref(d)
    return x


def bind(k, n, d): return {"sourceId": SOURCES[k]["id"], "nativeNodeId": n, "addressDecisionRef": ref(d)}


def contract(name, docs, endpoint, ctx, mid, shape, source_keys, graph_keys, bindings, structure, facts, accounts, roles, fit, loss):
    s, b, p = (docs[f"{k}.json"] for k in DOCS)
    nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[ctx]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": shape, "sources": [wpin(SOURCES[k]) for k in source_keys], "graphs": [wpin(GRAPHS[k]) for k in graph_keys],
                         "semanticDefinition": wpin(SEMANTIC), "targetInstance": wpin(TARGET), "mappingSet": wpin(MAPPING_SET),
                         "mappingId": mid, "memberPath": CONTEXTS[ctx]["body"]["memberPath"]},
            "inputBindings": bindings, "structure": structure,
            "valueFacts": facts, "nodeAccounts": accounts, "claimAccounts": roles, "containedNodes": [], "inboundWrites": [], "policies": g23.FULL_POLICIES,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.11.0", "id": f"synthetic/g211/contract-{name}", "version": "1.0.0", "body": body})


NO_STRUCTURE = {"words": [], "arrayElements": []}
PLC_ACCT = lambda: acct("n.r-plc", "computed-by-product", "the product reads the PLC")


def contracts(docs, D):
    v = {}
    # The count: the two words read raw and joined by decode-u32-words, with declared roles.
    word_roles = [role("c.r-low-word", "structure", "low word", D["low-role"]), role("c.r-high-word", "structure", "high word", D["high-role"]),
                  role("c.r-join-order", "structure", "word order", D["order-role"]), role("c.r-low-address", "address"), role("c.r-high-address", "address"),
                  role("c.r-low-type", "dataType"), role("c.r-high-type", "dataType"), role("c.r-join-state", "state"), role("c.r-count-type", "dataType"),
                  role("c.r-plc-address", "address")]
    dc = by(D["count-facts"])
    v["count"] = contract(
        "count", docs, "n.r-count", "count", "count", "graph", ["high", "low"], ["count"],
        [bind("high", "n.r-high", D["high-address"]), bind("low", "n.r-low", D["low-address"])],
        {"words": [{"nativeNodeId": "n.r-low", "role": "low", "decisionRef": ref(D["low-word"])}, {"nativeNodeId": "n.r-high", "role": "high", "decisionRef": ref(D["high-word"])}],
         "arrayElements": []},
        [fact(inp("high"), "valueType", "UInt16", claimed("c.r-high-type"), ["c.r-high-type"]), fact(inp("high"), "unit", "not-applicable", by(D["high-unit"])),
         fact(inp("low"), "valueType", "UInt16", claimed("c.r-low-type"), ["c.r-low-type"]), fact(inp("low"), "unit", "not-applicable", by(D["low-unit"])),
         fact(OUT_T, "valueType", "Double", dc, ["c.r-count-type"]), fact(OUT_T, "unit", "1", dc)],
        [acct("n.r-count", "represented-by-graph", "the decode node is the count", D["count-node"], [("count", "count")]),
         acct("n.r-join", "represented-by-graph", "the decode node joins the words", D["join-node"], [("count", "count")]),
         acct("n.r-low", "source-input", "read as the low word"), acct("n.r-high", "source-input", "read as the high word"), PLC_ACCT()],
        word_roles, {"status": "confirmed", "decisionRef": ref(D["count-fit"])}, "unknown")
    # Slot 2: the array read from D800 and element 2 picked by array-element.
    de = by(D["e2-facts"])
    v["slot-2"] = contract(
        "slot-2", docs, "n.r-arr-e2", "e2", "e2", "graph", ["arr"], ["element"], [bind("arr", "n.r-arr", D["arr-address"])],
        {"words": [], "arrayElements": [{"nativeNodeId": "n.r-arr-e2", "sourceId": SOURCES["arr"]["id"], "indices": [2], "decisionRef": ref(D["e2-element"])}]},
        [fact(inp("arr"), "valueType", "UInt16", claimed("c.r-arr-type"), ["c.r-arr-type"]), fact(inp("arr"), "unit", "1", by(D["arr-unit"])),
         fact(OUT_T, "valueType", "Double", de), fact(OUT_T, "unit", "1", de)],
        [acct("n.r-arr-e2", "represented-by-graph", "the element node is slot 2", D["e2-node"], [("element", "value")]),
         acct("n.r-arr", "source-input", "read as the array"), PLC_ACCT()],
        [role("c.r-arr-e2-index", "structure", "slot index", D["index-role"]), role("c.r-arr-lower", "structure", "lower bound", D["lower-role"]),
         role("c.r-arr-length", "structure", "length", D["length-role"]), role("c.r-arr-address", "address"), role("c.r-arr-type", "dataType"), role("c.r-plc-address", "address")],
        {"status": "confirmed", "decisionRef": ref(D["e2-fit"])}, "unknown")
    # The recipe: one contract per member, each reading its own register.
    for m in ("a", "b"):
        d = by(D[f"{m}-facts"])
        v[f"recipe-{m}"] = contract(
            f"recipe-{m}", docs, f"n.r-obj-{m}", m, m, "source", [m], [], [bind(m, f"n.r-obj-{m}", D[f"{m}-address"])], NO_STRUCTURE,
            [fact(inp(m), "valueType", "Int16", claimed(f"c.r-obj-{m}-type"), [f"c.r-obj-{m}-type"]), fact(inp(m), "unit", "1", d),
             fact(OUT_T, "valueType", "Double", d), fact(OUT_T, "unit", "1", d)],
            [acct(f"n.r-obj-{m}", "source-input", f"read as Press2.Recipe.{m.upper()}"), PLC_ACCT()],
            [role(f"c.r-obj-{m}-address", "address"), role(f"c.r-obj-{m}-type", "dataType"), role("c.r-plc-address", "address")],
            {"status": "confirmed", "decisionRef": ref(D[f"{m}-fit"])}, "none")
    # The temperature: a raw register stated in Cel (its unit after the scale step) and a linear node that keeps Cel.
    dt = by(D["temp-facts"])
    v["temp-scaled"] = contract(
        "temp-scaled", docs, "n.r-temp", "temp", "temp", "graph", ["temp"], ["temp"], [bind("temp", "n.r-temp-raw", D["temp-address"])], NO_STRUCTURE,
        [fact(inp("temp"), "valueType", "Int16", claimed("c.r-temp-raw-type"), ["c.r-temp-raw-type"]), fact(inp("temp"), "unit", "Cel", by(D["temp-raw-unit"])),
         fact(OUT_T, "valueType", "Double", dt), fact(OUT_T, "unit", "Cel", claimed("c.r-temp-unit"), ["c.r-temp-unit"])],
        [acct("n.r-temp", "represented-by-graph", "the linear node scales the raw value", D["temp-node"], [("temp", "temp")]),
         acct("n.r-temp-raw", "source-input", "read as the raw register"), PLC_ACCT()],
        [role("c.r-temp-scale", "scale"), role("c.r-temp-unit", "unit"), role("c.r-temp-raw-address", "address"), role("c.r-temp-raw-type", "dataType"),
         role("c.r-plc-address", "address")],
        {"status": "confirmed", "decisionRef": ref(D["temp-fit"])}, "lossy")
    return v


VALID = ("count", "slot-2", "recipe-a", "recipe-b", "temp-scaled")


def variants(v, D):
    out = []

    def var(name, base, change):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d["body"]); out.append((name, stamp(d)))

    def swap(b):
        for x in b["structure"]["words"]: x["role"] = {"low": "high", "high": "low"}[x["role"]]
    var("count-roles-swapped", "count", swap)
    var("count-high-undeclared", "count", lambda b: b["structure"].update(words=b["structure"]["words"][:1]))

    def units(b):
        b["assembly"].update(sources=[wpin(SOURCES["high-count"]), wpin(SOURCES["low-count"])], graphs=[wpin(GRAPHS["count-units"])], mappingId="count-units")
        b["inputBindings"] = [bind("high-count", "n.r-high", D["high-address"]), bind("low-count", "n.r-low", D["low-address"])]
        b["structure"]["words"] = [{"nativeNodeId": "n.r-low", "role": "low", "decisionRef": ref(D["low-word"])}, {"nativeNodeId": "n.r-high", "role": "high", "decisionRef": ref(D["high-word"])}]
        for f in b["valueFacts"]:
            if f["target"]["kind"] == "input":
                k = "high-count" if f["target"]["sourceId"] == SOURCES["high"]["id"] else "low-count"; f["target"]["sourceId"] = SOURCES[k]["id"]
                if f["field"] == "unit": f["wireValue"] = "1"
        for a in b["nodeAccounts"]:
            if a.get("graphNodes"): a["graphNodes"] = [{"graphId": GRAPHS["count-units"]["id"], "nodeId": "count"}]
    var("count-words-with-unit", "count", units)
    var("count-low-reads-join", "count", lambda b: b["inputBindings"][1].update(nativeNodeId="n.r-join"))
    var("slot-other-index", "slot-2", lambda b: b["structure"]["arrayElements"][0].update(indices=[3]))
    var("recipe-a-address-undecided", "recipe-a", lambda b: b["inputBindings"][0].pop("addressDecisionRef"))
    var("recipe-a-address-of-b", "recipe-a", lambda b: b["inputBindings"][0].update(addressDecisionRef=ref(D["b-address"])))
    var("recipe-a-reads-plc", "recipe-a", lambda b: b["inputBindings"][0].update(nativeNodeId="n.r-plc"))

    def count_unit(b):
        b["assembly"].update(sources=[wpin(SOURCES["temp-count"])], graphs=[wpin(GRAPHS["temp-count"])], mappingId="temp-count")
        b["inputBindings"] = [bind("temp-count", "n.r-temp-raw", D["temp-address"])]
        for f in b["valueFacts"]:
            if f["target"]["kind"] == "input":
                f["target"]["sourceId"] = SOURCES["temp-count"]["id"]
                if f["field"] == "unit": f.update(wireValue="1", basis=by(D["temp-raw-count"]))
        b["nodeAccounts"][0]["graphNodes"] = [{"graphId": GRAPHS["temp-count"]["id"], "nodeId": "temp"}]
    var("temp-linear-changes-unit", "temp-scaled", count_unit)
    return out


def files():
    out, docs = {}, snapshot_set()
    D = decisions(docs["interpretation-snapshot.json"])
    for name, d in docs.items(): out[f"set/{name}"] = raw(d)
    out["decisions.json"] = raw(list(D.values()))
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    v = contracts(docs, D); rows = []
    ctx = {"count": "count", "slot-2": "e2", "recipe-a": "a", "recipe-b": "b", "temp-scaled": "temp"}
    for n in VALID:
        out[f"valid/{n}.json"] = raw(v[n]); rows.append({"case": n, "contract": f"valid/{n}.json", "context": f"contexts/{ctx[n]}.json"})
    for name, doc in variants(v, D):
        c = "count" if name.startswith("count") else "e2" if name.startswith("slot") else "a" if name.startswith("recipe-a") else "temp"
        out[f"refused/{name}.json"] = raw(doc); rows.append({"case": name, "contract": f"refused/{name}.json", "context": f"contexts/{c}.json"})
    out["cases.json"] = raw({"note": "Synthetic cases judged by the editor 2.11.0 rules. Every case uses set/, decisions.json and wire/manifest.json, "
                             "and the context it names. Expected results are in oracle.json.", "set": "set", "decisions": "decisions.json", "cases": rows})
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
