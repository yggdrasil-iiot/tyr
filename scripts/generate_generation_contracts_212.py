"""Synthetic fixtures for editor 2.12.0 generation contracts (fixtures/solution-intake/generation-contract-2.12.0).

Written by Tyr. One 1.1.0 snapshot set, synthetic-selector-raw, in which the product reads a recipe number and three
candidate force registers and selects one force by the recipe number. Wire documents read the registers directly
(synthetic MELSEC-style D registers), 2.3.0 semantic contexts, review decisions, editor 2.12.0 contracts and refused
variants. No product file and no interpreter output. `--check` fails when a generated file is out of date. Expected
results live in oracle.json, written separately.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
from generate_synthetic_profiles import Set

OUT = R/"fixtures/solution-intake/generation-contract-2.12.0"
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
raw, wpin, ref, stamp, KNOWN = g23.raw, g23.wpin, g23.ref, g23.stamp, g23.KNOWN
NAME = "synthetic-selector-raw"
URN = "urn:tyr:concept:syn-g212."
EVIDENCE = [{"artifactId": "synthetic-g212-notes", "locator": {"kind": "text-line", "line": 1}}]
EQ = "syn-g212-press3"
CAST_D = {"op": "cast", "to": "Double", "overflow": "error", "rounding": "half-even"}
CANDIDATES = (("c0", "Press3.Recipe0.Force", "D610"), ("c1", "Press3.Recipe1.Force", "D620"), ("c2", "Press3.Recipe2.Force", "D630"))


# ---- the snapshot set ----
def snapshot_set():
    s = Set(NAME, NAME, "declared-complete", 6, [("selector-raw", "e" * 63 + "1")], 0)
    s.node("n.t-plc", "PLC3", "connection"); s.claim("c.t-plc-address", "n.t-plc", "address", "192.0.2.70")

    def register(nid, native, addr, dtype):
        s.node(nid, native); s.edge("e." + nid[2:] + "-plc", nid, "reference", "read", "n.t-plc", field="device")
        s.claim("c." + nid[2:] + "-address", nid, "address", addr); s.claim("c." + nid[2:] + "-type", nid, "dataType", dtype)
    register("n.t-idx", "Press3.RecipeNo", "D600", "Int16")
    for key, native, addr in CANDIDATES: register("n.t-" + key, native, addr, "Int16")
    s.node("n.t-sel", "Press3.Force#select", "operation", "stateless")
    s.edge("e.t-sel-idx", "n.t-sel", "input", "read", "n.t-idx", field="index")
    for i, (key, _, _) in enumerate(CANDIDATES): s.edge(f"e.t-sel-{key}", "n.t-sel", "input", "read", "n.t-" + key, field=f"candidate{i}")
    s.claim("c.t-sel-order", "n.t-sel", "candidateOrder", "by recipe number from 0")
    s.claim("c.t-sel-range", "n.t-sel", "outOfRange", "recipe number not configured")
    s.node("n.t-force", "Press3.Force"); s.edge("e.t-force-sel", "n.t-force", "input", "read", "n.t-sel")
    return s.documents()


# ---- wire ----
SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-g212-press", "version": "1.0.0", "members": [
    {"memberId": "force", "name": "force", "semanticId": URN + "force", "description": "Synthetic press force set point.", "valueType": "Double", "unit": KNOWN("1"),
     "role": "measurement", "range": None}]}
TARGET = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": EQ, "version": "1.0.0", "equipmentInstanceId": EQ, "label": "Synthetic press 3 (selector fixture)",
          "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}


def plc(key, index, vt="Int16", unit=KNOWN("1"), stage="already-engineered", words=1):
    return {"kind": "source-definition", "schemaVersion": "2.7.0", "id": f"syn-g212-{key}", "version": "1.0.0", "equipmentInstanceId": EQ,
            "connectionProfileRef": "syn-g212-melsec", "accessProfileRef": "melsec-device-v1", "status": "ready", "rawAddressText": f"D{index}", "addressRadix": 10,
            "access": {"kind": "device-register", "deviceArea": "D", "addressIndex": index, "addressUnit": "word16", "wordCount": words, "bitOffset": None},
            "rawRepresentation": {"mode": "bytes", "valueType": vt, "byteOrder": "little", "wordOrder": "low-first"}, "inputStage": stage, "unit": unit,
            "evidenceRefs": EVIDENCE, "viewOf": None, "sourceKind": "plc", "accessMode": "read"}


SOURCES = {"idx": plc("idx", 600, stage="raw"), "idx-unit": plc("idx-unit", 600, unit=KNOWN("kPa"), stage="raw"),
           **{key: plc(key, int(addr[1:])) for key, _, addr in CANDIDATES}, "c2-wide": plc("c2-wide", 630, vt="Int32", words=2)}


def src(k): return {"kind": "source", "sourceRef": {"id": SOURCES[k]["id"], "version": "1.0.0"}}


def selector(gid, index="idx", cands=("c0", "c1", "c2"), policy="reject", default=None, previous=None):
    inputs = {"index": src(index), **({"previousIndex": src(previous)} if previous else {}), **{f"candidate{i}": src(k) for i, k in enumerate(cands)}}
    n = {"nodeId": "force", "op": "bounded-selector", "inputs": inputs, "valueType": "Int16", "unit": KNOWN("1"), "evidenceRefs": EVIDENCE, "outOfRange": policy}
    if default is not None: n["defaultCandidate"] = default
    return {"kind": "value-graph", "schemaVersion": "2.17.0", "id": f"syn-g212-{gid}", "version": "1.0.0", "equipmentInstanceId": EQ, "nodes": [n]}


GRAPHS = {"select": selector("select"), "select-default": selector("select-default", policy="default-candidate", default=0),
          "select-previous": selector("select-previous", previous="idx"), "select-wide": selector("select-wide", cands=("c0", "c1", "c2-wide")),
          "select-index-unit": selector("select-index-unit", index="idx-unit")}
P_FORCE = [{"kind": "member", "memberId": "force"}]


def mapping(mid, g):
    return {"mappingId": mid, "valueRef": {"kind": "graph", "graphRef": {"id": GRAPHS[g]["id"], "version": "1.0.0"}, "nodeId": "force"}, "memberPath": P_FORCE,
            "transform": [CAST_D], "outputUnit": KNOWN("1"), "invalidValuePolicy": "bad-quality", "evidenceRefs": EVIDENCE, "temporalPolicy": g23.TEMPORAL}


MAPPING_SET = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-g212-mapping", "version": "1.0.0", "equipmentInstanceId": EQ,
               "targetInstanceRef": {"id": EQ, "version": "1.0.0"}, "mappings": [mapping(g, g) for g in GRAPHS]}
WIRE = {"semantic.json": SEMANTIC, "target.json": TARGET, "mapping-set.json": MAPPING_SET, **{f"source-{k}.json": v for k, v in SOURCES.items()},
        **{f"graph-{k}.json": v for k, v in GRAPHS.items()}}


# ---- context and decisions ----
CONTEXT = g23.context("force", "Press force set point of the active recipe.")
CONTEXT["body"]["semanticDefinition"] = wpin(SEMANTIC); CONTEXT["body"]["memberPath"] = P_FORCE; CONTEXT["id"] = "synthetic/g212/context-force"; stamp(CONTEXT)
DECISIONS = [("idx-address", "node", "n.t-idx", "Register D600 is the register the address claim of Press3.RecipeNo names."),
             ("idx-unit", "node", "n.t-idx", "The recipe number is a raw integer without a unit."),
             *[(f"{k}-address", "node", "n.t-" + k, f"Register {a} is the register the address claim of {n} names.") for k, n, a in CANDIDATES],
             *[(f"{k}-unit", "node", "n.t-" + k, f"{n} is an engineered force set point without a unit.") for k, n, a in CANDIDATES],
             ("c2-wide-type", "node", "n.t-c2", "Press3.Recipe2.Force is read as Int32 over two words from D630."),
             ("select", "node", "n.t-sel", "The product step picks the force of recipe 0, 1 or 2 by the recipe number read from D600, and refuses other numbers."),
             ("select-default", "node", "n.t-sel", "The product step picks the force of recipe 0, 1 or 2 by the recipe number, and recipe 0 for other numbers."),
             ("order-role", "claim", "c.t-sel-order", "The candidate-order claim states how the candidates are numbered: a structure."),
             ("range-role", "claim", "c.t-sel-range", "The out-of-range claim states what happens to other numbers: a structure."),
             ("sel-node", "node", "n.t-sel", "The graph's selector node stands for the selecting step."),
             ("force-node", "node", "n.t-force", "Press3.Force is the selected value; the graph's selector node stands for it."),
             ("force-facts", "node", "n.t-force", "Press3.Force is read as Double without a unit."),
             ("force-fit", "node", "n.t-force", "Press3.Force is the force set point the context describes.")]


def decisions(snapshot):
    out, previous = {}, None
    for i, (name, kind, tid, reason) in enumerate(DECISIONS):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/g212/decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": kind, "id": tid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-c", "reason": reason, "decidedAt": f"2026-12-19T12:00:{i:02d}Z", "previousDecisionDigest": previous,
                            "evidenceRefs": ["synthetic press 3 notes"]}})
        out[name] = d; previous = d["digest"]
    return out


# ---- contracts ----
def by(d): return {"decisionRef": ref(d)}
def fact(target, field, value, basis, considered=()): return {"target": target, "field": field, "wireValue": value, "claimsConsidered": list(considered), "basis": basis}
def inp(k): return {"kind": "input", "sourceId": SOURCES[k]["id"]}
OUT_T = {"kind": "output"}
NODE_OF = {"idx": "n.t-idx", "c0": "n.t-c0", "c1": "n.t-c1", "c2": "n.t-c2"}


def acct(n, a, why, d=None, graph=None):
    x = {"nodeId": n, "account": a, "reason": why}
    if graph: x["graphNodes"] = [{"graphId": GRAPHS[graph]["id"], "nodeId": "force"}]
    if d: x["decisionRef"] = ref(d)
    return x


def role(cid, r, why="as stated", d=None):
    x = {"claimId": cid, "role": r, "reason": why}
    if d: x["decisionRef"] = ref(d)
    return x


def contract(name, docs, D, graph, decl):
    s, b, p = (docs[f"{k}.json"] for k in DOCS)
    endpoint = "n.t-force"; nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    keys = ("c0", "c1", "c2", "idx")
    facts = []
    for k in keys:
        facts += [fact(inp(k), "valueType", "Int16", {"claimIds": [f"c.t-{k}-type"]}, [f"c.t-{k}-type"]), fact(inp(k), "unit", "1", by(D[f"{k}-unit"]))]
    df = by(D["force-facts"]); facts += [fact(OUT_T, "valueType", "Double", df), fact(OUT_T, "unit", "1", df)]
    roles = [role("c.t-plc-address", "address"), role("c.t-sel-order", "structure", "candidate order", D["order-role"]),
             role("c.t-sel-range", "structure", "out-of-range policy", D["range-role"]), role("c.t-sel-state", "state")]
    roles += [role(f"c.t-{k}-{f}", r) for k in keys for f, r in (("address", "address"), ("type", "dataType"))]
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXT), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": "graph", "sources": [wpin(SOURCES[k]) for k in keys], "graphs": [wpin(GRAPHS[graph])],
                         "semanticDefinition": wpin(SEMANTIC), "targetInstance": wpin(TARGET), "mappingSet": wpin(MAPPING_SET), "mappingId": graph, "memberPath": P_FORCE},
            "inputBindings": [{"sourceId": SOURCES[k]["id"], "nativeNodeId": NODE_OF[k], "addressDecisionRef": ref(D[f"{k}-address"])} for k in keys],
            "structure": {"words": [], "arrayElements": [], "selectors": [decl]},
            "valueFacts": facts,
            "nodeAccounts": [acct("n.t-force", "represented-by-graph", "the selector node is the force", D["force-node"], graph),
                             acct("n.t-sel", "represented-by-graph", "the selector node selects", D["sel-node"], graph),
                             *[acct(NODE_OF[k], "source-input", "read directly") for k in keys], acct("n.t-plc", "computed-by-product", "the product reads the PLC")],
            "claimAccounts": roles, "containedNodes": [], "inboundWrites": [],
            "policies": dict(g23.FULL_POLICIES, selection={"status": "referenced", "field": "outOfRange"}),
            "businessFit": {"status": "confirmed", "decisionRef": ref(D["force-fit"])}, "interpretationLoss": "unknown", "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.12.0", "id": f"synthetic/g212/contract-{name}", "version": "1.0.0", "body": body})


def declaration(D, graph, policy="reject", default=None, decision="select"):
    x = {"nativeNodeId": "n.t-sel", "graphId": GRAPHS[graph]["id"], "nodeId": "force", "indexNodeId": "n.t-idx", "candidateNodeIds": ["n.t-c0", "n.t-c1", "n.t-c2"],
         "outOfRange": policy, "decisionRef": ref(D[decision])}
    if default is not None: x["defaultCandidate"] = default
    return x


VALID = ("select", "select-default")


def files():
    global D_
    out, docs = {}, snapshot_set()
    D = D_ = decisions(docs["interpretation-snapshot.json"])
    for name, d in docs.items(): out[f"set/{name}"] = raw(d)
    out["decisions.json"] = raw(list(D.values()))
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    out["contexts/force.json"] = raw(CONTEXT)
    v = {"select": contract("select", docs, D, "select", declaration(D, "select")),
         "select-default": contract("select-default", docs, D, "select-default", declaration(D, "select-default", "default-candidate", 0, "select-default"))}
    rows = [{"case": n, "contract": f"valid/{n}.json", "context": "contexts/force.json"} for n in VALID]
    for n in VALID: out[f"valid/{n}.json"] = raw(v[n])
    refused = []

    def var(name, base, change):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d["body"]); refused.append((name, stamp(d)))

    def with_graph(g, sources=None, decl=None):
        def change(b):
            b["assembly"].update(graphs=[wpin(GRAPHS[g])], mappingId=g)
            for a in b["nodeAccounts"]:
                if a.get("graphNodes"): a["graphNodes"] = [{"graphId": GRAPHS[g]["id"], "nodeId": "force"}]
            b["structure"]["selectors"][0]["graphId"] = GRAPHS[g]["id"]
            if sources:
                old, new = sources
                b["assembly"]["sources"] = sorted([p for p in b["assembly"]["sources"] if p["id"] != SOURCES[old]["id"]] + [wpin(SOURCES[new])], key=lambda p: p["id"])
                for x in b["inputBindings"]:
                    if x["sourceId"] == SOURCES[old]["id"]: x["sourceId"] = SOURCES[new]["id"]
                for f in b["valueFacts"]:
                    if f["target"].get("sourceId") == SOURCES[old]["id"]:
                        f["target"]["sourceId"] = SOURCES[new]["id"]
                        if f["field"] == "valueType" and f["wireValue"] != SOURCES[new]["rawRepresentation"]["valueType"]:
                            f.update(wireValue=SOURCES[new]["rawRepresentation"]["valueType"], basis=by(D_[f"{new}-type"]))
                        if f["field"] == "unit": f["wireValue"] = SOURCES[new]["unit"]["code"]
        return change
    var("select-previous-index", "select", with_graph("select-previous"))
    var("select-candidates-swapped", "select", lambda b: b["structure"]["selectors"][0].update(candidateNodeIds=["n.t-c1", "n.t-c0", "n.t-c2"]))
    var("select-policy-not-referenced", "select", lambda b: b["policies"].update(selection={"status": "not-applicable", "reason": "one source"}))
    var("select-declared-default", "select", lambda b: b["structure"]["selectors"][0].update(outOfRange="default-candidate", defaultCandidate=0))
    var("select-undeclared", "select", lambda b: b["structure"].update(selectors=[]))
    var("select-index-from-candidate", "select", lambda b: b["structure"]["selectors"][0].update(indexNodeId="n.t-c0"))
    var("select-wide-candidate", "select", with_graph("select-wide", ("c2", "c2-wide")))
    var("select-index-with-unit", "select", with_graph("select-index-unit", ("idx", "idx-unit")))
    for name, doc in refused:
        out[f"refused/{name}.json"] = raw(doc); rows.append({"case": name, "contract": f"refused/{name}.json", "context": "contexts/force.json"})
    out["cases.json"] = raw({"note": "Synthetic cases judged by the editor 2.12.0 rules. Every case uses set/, decisions.json and wire/manifest.json, "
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
