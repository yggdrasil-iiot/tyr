"""Synthetic fixtures for SI04: a value built from words, an array element and an object at scattered addresses (fixtures/solution-intake/structure-2.7.0).

Written by Tyr. One 1.1.0 snapshot set, synthetic-structure-like, in which the product combines two 16-bit registers into
a total (low and high word roles, a word order), publishes element 2 of an array whose bounds it states, and publishes
an object whose two members sit at addresses far apart. Wire documents, 2.3.0 semantic contexts, review decisions,
editor 2.7.0 contracts and refused variants. Each contract is judged by the 2.7.0 rules; nothing new is added. No
product file and no interpreter output. `--check` fails when a generated file is out of date. Expected results live in
oracle.json, written separately.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
from generate_synthetic_profiles import Set

OUT = R/"fixtures/solution-intake/structure-2.7.0"
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
raw, wpin, ref, stamp, KNOWN = g23.raw, g23.wpin, g23.ref, g23.stamp, g23.KNOWN
NAME = "synthetic-structure-like"
URN = "urn:tyr:concept:syn-st27."
EVIDENCE = [{"artifactId": "synthetic-st27-notes", "locator": {"kind": "text-line", "line": 1}}]
EQ = "syn-st27-press1"
CAST_D = {"op": "cast", "to": "Double", "overflow": "error", "rounding": "half-even"}


# ---- the snapshot set ----
def snapshot_set():
    s = Set(NAME, NAME, "declared-complete", 6, [("structure", "c" * 63 + "1")], 0)
    s.node("n.s-plc", "PLC1", "connection"); s.claim("c.s-plc-address", "n.s-plc", "address", "192.0.2.50")
    for nid, native, addr, word in (("n.s-low", "Press1.Total.Low", "40701", "low"), ("n.s-high", "Press1.Total.High", "40702", "high")):
        s.node(nid, native); s.edge("e." + nid[2:] + "-plc", nid, "reference", "read", "n.s-plc", field="device")
        s.claim("c." + nid[2:] + "-address", nid, "address", addr); s.claim("c." + nid[2:] + "-word", nid, "wordRole", word)
    s.node("n.s-combine", "Press1.Total#combine", "operation", "stateless")
    s.edge("e.s-combine-low", "n.s-combine", "input", "read", "n.s-low", field="low"); s.edge("e.s-combine-high", "n.s-combine", "input", "read", "n.s-high", field="high")
    s.claim("c.s-combine-order", "n.s-combine", "wordOrder", "high-first")
    s.node("n.s-total", "Press1.Total"); s.edge("e.s-total-combine", "n.s-total", "input", "read", "n.s-combine")
    s.node("n.s-arr", "Press1.Slots"); s.edge("e.s-arr-plc", "n.s-arr", "reference", "read", "n.s-plc", field="device")
    s.claim("c.s-arr-address", "n.s-arr", "address", "40801"); s.claim("c.s-arr-lower", "n.s-arr", "lowerBound", "1"); s.claim("c.s-arr-length", "n.s-arr", "length", "4")
    s.node("n.s-arr-e2", "Press1.Slots[2]"); s.edge("e.s-arr-e2-arr", "n.s-arr-e2", "reference", "read", "n.s-arr", field="array")
    s.claim("c.s-arr-e2-index", "n.s-arr-e2", "index", "2")
    for nid, native, addr in (("n.s-obj-a", "Press1.Recipe.A", "41001"), ("n.s-obj-b", "Press1.Recipe.B", "45001")):
        s.node(nid, native); s.edge("e." + nid[2:] + "-plc", nid, "reference", "read", "n.s-plc", field="device")
        s.claim("c." + nid[2:] + "-address", nid, "address", addr)
    return s.documents()


# ---- wire ----
def leaf(mid, vt="Double", unit="1"): return {"memberId": mid, "name": mid, "semanticId": URN + mid, "description": f"Synthetic {mid}.", "valueType": vt, "unit": KNOWN(unit), "role": "measurement", "range": None}


SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-st27-press", "version": "1.0.0", "members": [
    leaf("total"),
    {"memberId": "recipe", "name": "recipe", "semanticId": URN + "recipe", "description": "Synthetic recipe object.", "valueType": "Structure", "members": [leaf("a"), leaf("b")]},
    {"memberId": "slots", "name": "slots", "semanticId": URN + "slots", "description": "Synthetic slot array.", "valueType": "StructureArray", "shape": [4], "lowerBounds": [1],
     "members": [leaf("value")]}]}
TARGET = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": EQ, "version": "1.0.0", "equipmentInstanceId": EQ, "label": "Synthetic press (structure fixture)",
          "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}


def source(key, tag, vt, unit, stage):
    s = g23.source(f"syn-st27-{key}", tag, vt, unit, stage=stage, eq=EQ)
    s["access"].update(solutionInstanceRef="syn-st27-site1", solutionName=NAME); s["evidenceRefs"] = EVIDENCE
    return s


SOURCES = {"total": source("total", "Press1.Total", "Double", KNOWN("1"), "already-engineered"),
           "low": source("low", "Press1.Total.Low", "Int32", KNOWN("1"), "raw"), "high": source("high", "Press1.Total.High", "Int32", KNOWN("1"), "raw"),
           "e2": source("e2", "Press1.Slots[2]", "Double", KNOWN("1"), "already-engineered"), "arr": source("arr", "Press1.Slots", "Int32", KNOWN("1"), "raw"),
           "a": source("a", "Press1.Recipe.A", "Double", KNOWN("1"), "already-engineered"), "b": source("b", "Press1.Recipe.B", "Double", KNOWN("1"), "already-engineered")}


def src(k): return {"kind": "source", "sourceRef": {"id": SOURCES[k]["id"], "version": "1.0.0"}}
def nref(n): return {"kind": "node", "nodeId": n}
def gnode(nid, op, inputs, vt="Decimal", **extra): return {"nodeId": nid, "op": op, "inputs": inputs, "valueType": vt, "unit": KNOWN("1"), "evidenceRefs": EVIDENCE, **extra}
def graph(gid, nodes): return {"kind": "value-graph", "schemaVersion": "2.17.0", "id": f"syn-st27-{gid}", "version": "1.0.0", "equipmentInstanceId": EQ, "nodes": nodes}


GRAPHS = {
    "decode": graph("decode", [gnode("total", "decode-u32-words", {"low": src("low"), "high": src("high")}, vt="UInt32")]),
    "imitate": graph("imitate", [gnode("high-part", "linear", {"value": src("high")}, factor="65536", offset="0"),
                                 gnode("total", "add", {"left": nref("high-part"), "right": src("low")})]),
    "element": graph("element", [gnode("value", "array-element", {"value": src("arr")}, vt="Int32", indices=[2])]),
}


def mapping(mid, value, path, transform=()):
    return {"mappingId": mid, "valueRef": value, "memberPath": path, "transform": list(transform), "outputUnit": KNOWN("1"), "invalidValuePolicy": "bad-quality",
            "evidenceRefs": EVIDENCE, "temporalPolicy": g23.TEMPORAL}


def gval(k, n): return {"kind": "graph", "graphRef": {"id": GRAPHS[k]["id"], "version": "1.0.0"}, "nodeId": n}


P_TOTAL = [{"kind": "member", "memberId": "total"}]
P_A = [{"kind": "member", "memberId": "recipe"}, {"kind": "member", "memberId": "a"}]
P_B = [{"kind": "member", "memberId": "recipe"}, {"kind": "member", "memberId": "b"}]
P_E2 = [{"kind": "member", "memberId": "slots"}, {"kind": "index", "indices": [2]}, {"kind": "member", "memberId": "value"}]
MAPPING_SET = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-st27-mapping", "version": "1.0.0", "equipmentInstanceId": EQ,
               "targetInstanceRef": {"id": EQ, "version": "1.0.0"}, "mappings": [
                   mapping("total", src("total"), P_TOTAL), mapping("total-decode", gval("decode", "total"), P_TOTAL, (CAST_D,)),
                   mapping("total-imitate", gval("imitate", "total"), P_TOTAL, (CAST_D,)),
                   mapping("e2", src("e2"), P_E2), mapping("e2-element", gval("element", "value"), P_E2, (CAST_D,)),
                   mapping("a", src("a"), P_A), mapping("b", src("b"), P_B)]}
WIRE = {"semantic.json": SEMANTIC, "target.json": TARGET, "mapping-set.json": MAPPING_SET, **{f"source-{k}.json": v for k, v in SOURCES.items()},
        **{f"graph-{k}.json": v for k, v in GRAPHS.items()}}


# ---- contexts and decisions ----
def context(name, path, definition):
    c = g23.context(name, definition)
    c["body"]["semanticDefinition"] = wpin(SEMANTIC); c["body"]["memberPath"] = path; c["id"] = f"synthetic/st27/context-{name}"
    return stamp(c)


CONTEXTS = {"total": context("total", P_TOTAL, "Parts pressed since the counter was last reset."),
            "a": context("a", P_A, "First parameter of the active recipe."), "b": context("b", P_B, "Second parameter of the active recipe."),
            "e2": context("e2", P_E2, "Value held in slot 2 of the press.")}
DECISIONS = [("total-facts", "node", "n.s-total", "Press1.Total is published as Double."),
             ("total-fit", "node", "n.s-total", "Press1.Total is the pressed-part count the context describes."),
             ("low-facts", "node", "n.s-low", "Press1.Total.Low is a raw Int32 register."),
             ("high-facts", "node", "n.s-high", "Press1.Total.High is a raw Int32 register."),
             ("total-node", "node", "n.s-total", "Press1.Total is the combined words; the graph's add node stands for it."),
             ("combine-node", "node", "n.s-combine", "The combining step joins the words; the graph's add node stands for it."),
             ("low-role", "claim", "c.s-low-word", "The word-role claim says which word this register is: a structure."),
             ("high-role", "claim", "c.s-high-word", "The word-role claim says which word this register is: a structure."),
             ("order-role", "claim", "c.s-combine-order", "The word-order claim states how the words are joined: a structure."),
             ("e2-facts", "node", "n.s-arr-e2", "Press1.Slots[2] is published as Double."),
             ("e2-fit", "node", "n.s-arr-e2", "Slot 2 is the slot value the context describes."),
             ("arr-facts", "node", "n.s-arr", "Press1.Slots is read as a raw Int32."),
             ("lower-role", "claim", "c.s-arr-lower", "The lower-bound claim states where the array starts: a structure."),
             ("length-role", "claim", "c.s-arr-length", "The length claim states how many slots there are: a structure."),
             ("index-role", "claim", "c.s-arr-e2-index", "The index claim says which slot this is: a structure."),
             ("a-facts", "node", "n.s-obj-a", "Press1.Recipe.A is published as Double."),
             ("a-fit", "node", "n.s-obj-a", "Recipe.A is the recipe parameter the context describes."),
             ("b-facts", "node", "n.s-obj-b", "Press1.Recipe.B is published as Double."),
             ("b-fit", "node", "n.s-obj-b", "Recipe.B is the recipe parameter the context describes.")]


def decisions(snapshot):
    out, previous = {}, None
    for i, (name, kind, tid, reason) in enumerate(DECISIONS):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/st27/decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": kind, "id": tid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-c", "reason": reason, "decidedAt": f"2026-12-18T14:00:{i:02d}Z", "previousDecisionDigest": previous,
                            "evidenceRefs": ["synthetic press notes"]}})
        out[name] = d; previous = d["digest"]
    return out


# ---- contracts ----
def by(d): return {"decisionRef": ref(d)}
def fact(target, field, value, basis, considered=()): return {"target": target, "field": field, "wireValue": value, "claimsConsidered": list(considered), "basis": basis}
def inp(k): return {"kind": "input", "sourceId": SOURCES[k]["id"]}
OUT_T = {"kind": "output"}


def acct(n, a, why, d=None, gnodes=()):
    x = {"nodeId": n, "account": a, "reason": why}
    if gnodes: x["graphNodes"] = [{"graphId": GRAPHS[g]["id"], "nodeId": ni} for g, ni in gnodes]
    if d: x["decisionRef"] = ref(d)
    return x


def role(cid, r, why, d=None):
    x = {"claimId": cid, "role": r, "reason": why}
    if d: x["decisionRef"] = ref(d)
    return x


def contract(name, docs, endpoint, ctx, mid, shape, source_keys, graph_keys, bindings, facts, accounts, roles, fit, loss):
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
            "inputBindings": [{"sourceId": SOURCES[k]["id"], "nativeNodeId": n} for k, n in bindings],
            "valueFacts": facts, "nodeAccounts": accounts, "claimAccounts": roles, "containedNodes": [], "inboundWrites": [], "policies": g23.FULL_POLICIES,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.7.0", "id": f"synthetic/st27/contract-{name}", "version": "1.0.0", "body": body})


def contracts(docs, D):
    v = {}
    words = [role("c.s-low-word", "structure", "low word", D["low-role"]), role("c.s-high-word", "structure", "high word", D["high-role"]),
             role("c.s-combine-order", "structure", "word order", D["order-role"]), role("c.s-low-address", "address", "low word address"),
             role("c.s-high-address", "address", "high word address"), role("c.s-combine-state", "state", "stateless step"), role("c.s-plc-address", "address", "PLC address")]
    tfit = {"status": "confirmed", "decisionRef": ref(D["total-fit"])}
    dt = by(D["total-facts"])
    # The total as the product publishes it: the word structure stays in the claims, accounted one by one.
    v["total"] = contract("total", docs, "n.s-total", "total", "total", "source", ["total"], [], [("total", "n.s-total")],
                          [fact(inp("total"), "valueType", "Double", dt), fact(inp("total"), "unit", "1", dt), fact(OUT_T, "valueType", "Double", dt), fact(OUT_T, "unit", "1", dt)],
                          [acct("n.s-total", "source-input", "read as Press1.Total"), acct("n.s-combine", "computed-by-product", "the product joins the words"),
                           acct("n.s-low", "computed-by-product", "the product reads the low word"), acct("n.s-high", "computed-by-product", "the product reads the high word"),
                           acct("n.s-plc", "computed-by-product", "the product reads the PLC")],
                          words, tfit, "none")
    # The two words read raw and joined by an imitation (high times 65536 plus low); the combining step is left out.
    dl, dh = by(D["low-facts"]), by(D["high-facts"])
    imit_facts = [fact(inp("high"), "valueType", "Int32", dh), fact(inp("high"), "unit", "1", dh), fact(inp("low"), "valueType", "Int32", dl), fact(inp("low"), "unit", "1", dl),
                  fact(OUT_T, "valueType", "Double", dt), fact(OUT_T, "unit", "1", dt)]
    imit_accts = [acct("n.s-total", "represented-by-graph", "the add node stands for the total", D["total-node"], [("imitate", "total")]),
                  acct("n.s-combine", "not-represented", "the graph does not state a word order"),
                  acct("n.s-low", "source-input", "read as the low word"), acct("n.s-high", "source-input", "read as the high word"),
                  acct("n.s-plc", "computed-by-product", "the product reads the PLC")]
    v["total-imitation"] = contract("total-imitation", docs, "n.s-total", "total", "total-imitate", "graph", ["high", "low"], ["imitate"],
                                    [("high", "n.s-high"), ("low", "n.s-low")], imit_facts, imit_accts, words, tfit, "unsupported")
    # Slot 2 as the product publishes it: bounds and index stay in the claims.
    de = by(D["e2-facts"])
    e2_roles = [role("c.s-arr-e2-index", "structure", "slot index", D["index-role"]), role("c.s-arr-lower", "structure", "array lower bound", D["lower-role"]),
                role("c.s-arr-length", "structure", "array length", D["length-role"]), role("c.s-arr-address", "address", "array address"),
                role("c.s-plc-address", "address", "PLC address")]
    v["slot-2"] = contract("slot-2", docs, "n.s-arr-e2", "e2", "e2", "source", ["e2"], [], [("e2", "n.s-arr-e2")],
                           [fact(inp("e2"), "valueType", "Double", de), fact(inp("e2"), "unit", "1", de), fact(OUT_T, "valueType", "Double", de), fact(OUT_T, "unit", "1", de)],
                           [acct("n.s-arr-e2", "source-input", "read as Press1.Slots[2]"), acct("n.s-arr", "computed-by-product", "the product holds the array"),
                            acct("n.s-plc", "computed-by-product", "the product reads the PLC")],
                           e2_roles, {"status": "confirmed", "decisionRef": ref(D["e2-fit"])}, "none")
    # The recipe object: one contract per member, each with its own address.
    for m in ("a", "b"):
        d = by(D[f"{m}-facts"])
        v[f"recipe-{m}"] = contract(f"recipe-{m}", docs, f"n.s-obj-{m}", m, m, "source", [m], [], [(m, f"n.s-obj-{m}")],
                                    [fact(inp(m), "valueType", "Double", d), fact(inp(m), "unit", "1", d), fact(OUT_T, "valueType", "Double", d), fact(OUT_T, "unit", "1", d)],
                                    [acct(f"n.s-obj-{m}", "source-input", f"read as Press1.Recipe.{m.upper()}"), acct("n.s-plc", "computed-by-product", "the product reads the PLC")],
                                    [role(f"c.s-obj-{m}-address", "address", "member address"), role("c.s-plc-address", "address", "PLC address")],
                                    {"status": "confirmed", "decisionRef": ref(D[f"{m}-fit"])}, "none")
    return v


VALID = ("total", "total-imitation", "slot-2", "recipe-a", "recipe-b")


def variants(v, D):
    out = []

    def var(name, base, change):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d["body"]); out.append((name, stamp(d)))

    def decode(b):
        b["assembly"].update(graphs=[wpin(GRAPHS["decode"])], mappingId="total-decode")
        next(a for a in b["nodeAccounts"] if a["nodeId"] == "n.s-total")["graphNodes"] = [{"graphId": GRAPHS["decode"]["id"], "nodeId": "total"}]
    var("total-decode", "total-imitation", decode)
    var("total-combine-represented", "total-imitation", lambda b: next(a for a in b["nodeAccounts"] if a["nodeId"] == "n.s-combine").update(
        account="represented-by-graph", reason="the add node stands for the join", graphNodes=[{"graphId": GRAPHS["imitate"]["id"], "nodeId": "total"}],
        decisionRef=ref(D["combine-node"])))
    var("total-low-address-unaccounted", "total", lambda b: b.update(claimAccounts=[x for x in b["claimAccounts"] if x["claimId"] != "c.s-low-address"]))
    var("total-word-role-undecided", "total", lambda b: next(x for x in b["claimAccounts"] if x["claimId"] == "c.s-high-word").pop("decisionRef"))
    var("total-imitation-loss-none", "total-imitation", lambda b: b.update(interpretationLoss="none"))

    def element(b):
        a = b["assembly"]; a.update(shape="graph", sources=[wpin(SOURCES["arr"])], graphs=[wpin(GRAPHS["element"])], mappingId="e2-element")
        b["inputBindings"] = [{"sourceId": SOURCES["arr"]["id"], "nativeNodeId": "n.s-arr"}]
        da = by(D["arr-facts"])
        b["valueFacts"] = [fact(inp("arr"), "valueType", "Int32", da), fact(inp("arr"), "unit", "1", da)] + [f for f in b["valueFacts"] if f["target"]["kind"] == "output"]
        b["nodeAccounts"] = [acct("n.s-arr-e2", "represented-by-graph", "the element node is the slot", D["e2-facts"], [("element", "value")]),
                             acct("n.s-arr", "source-input", "read as the array"), acct("n.s-plc", "computed-by-product", "the product reads the PLC")]
    var("slot-2-element", "slot-2", element)
    var("recipe-a-as-b", "recipe-a", lambda b: b["assembly"].update(memberPath=P_B))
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
    ctx = {"total": "total", "total-imitation": "total", "slot-2": "e2", "recipe-a": "a", "recipe-b": "b"}
    for n in VALID:
        out[f"valid/{n}.json"] = raw(v[n]); rows.append({"case": n, "contract": f"valid/{n}.json", "context": f"contexts/{ctx[n]}.json"})
    base = {"total-decode": "total", "total-combine-represented": "total", "total-low-address-unaccounted": "total", "total-word-role-undecided": "total",
            "total-imitation-loss-none": "total", "slot-2-element": "e2", "recipe-a-as-b": "a"}
    for name, doc in variants(v, D):
        out[f"refused/{name}.json"] = raw(doc); rows.append({"case": name, "contract": f"refused/{name}.json", "context": f"contexts/{base[name]}.json"})
    out["cases.json"] = raw({"note": "Synthetic SI04 cases judged by the editor 2.7.0 rules. Every case uses set/, decisions.json and wire/manifest.json, "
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
