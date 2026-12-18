"""Synthetic fixtures for SI02: two virtual formats that describe one oven temperature (fixtures/solution-intake/compare-2.7.0).

Written by Tyr. Two 1.1.0 snapshot sets: synthetic-oven-tag-like publishes an engineered tag, synthetic-oven-register-like
a raw register and the engineered tag computed from it. Wire documents, 2.3.0 semantic contexts, review decisions per
set, editor 2.7.0 contracts and the pairs to compare. No product file and no interpreter output. `--check` fails when a
generated file is out of date. Which pairs converge is declared in oracle.json, written separately.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
from generate_synthetic_profiles import Set

OUT = R/"fixtures/solution-intake/compare-2.7.0"
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
raw, wpin, ref, stamp, KNOWN = g23.raw, g23.wpin, g23.ref, g23.stamp, g23.KNOWN
URN = "urn:tyr:concept:syn-cmp27."
EVIDENCE = [{"artifactId": "synthetic-cmp27-notes", "locator": {"kind": "text-line", "line": 1}}]
CAST_D = {"op": "cast", "to": "Double", "overflow": "error", "rounding": "half-even"}
CAST_I = {"op": "cast", "to": "Int32", "overflow": "error", "rounding": "half-even"}
NAMES = {"a": "synthetic-oven-tag-like", "b": "synthetic-oven-register-like"}


# ---- snapshot sets ----
def set_a():
    s = Set(NAMES["a"], NAMES["a"], "declared-complete", 4, [("oven-tag", "e" * 63 + "1")], 0)
    s.node("n.a-plc", "PLC1", "connection"); s.claim("c.a-plc-address", "n.a-plc", "address", "192.0.2.40")
    for nid, native, addr in (("n.a-oven1-temp", "Oven1.Temp", "40501"), ("n.a-oven1-sp", "Oven1.Setpoint", "40502")):
        s.node(nid, native); s.edge("e." + nid[2:] + "-plc", nid, "reference", "read", "n.a-plc", field="device")
        s.claim("c." + nid[2:] + "-unit", nid, "unit", "Cel"); s.claim("c." + nid[2:] + "-address", nid, "address", addr)
    return s.documents()


def set_b():
    s = Set(NAMES["b"], NAMES["b"], "declared-complete", 4, [("oven-register", "f" * 63 + "1")], 0)
    s.node("n.b-ch1", "Ch1", "connection"); s.claim("c.b-ch1-address", "n.b-ch1", "address", "192.0.2.41")
    s.node("n.b-oven1-reg", "Ch1.Oven1.TempReg"); s.edge("e.b-oven1-reg-ch1", "n.b-oven1-reg", "reference", "read", "n.b-ch1", field="device")
    s.claim("c.b-oven1-reg-address", "n.b-oven1-reg", "address", "400501")
    s.node("n.b-oven1-temp", "Ch1.Oven1.Temperature"); s.edge("e.b-oven1-temp-reg", "n.b-oven1-temp", "input", "read", "n.b-oven1-reg")
    s.claim("c.b-oven1-temp-scale", "n.b-oven1-temp", "scale", "0.1"); s.claim("c.b-oven1-temp-unit", "n.b-oven1-temp", "unit", "Cel")
    return s.documents()


# ---- wire ----
def leaf(mid): return {"memberId": mid, "name": mid, "semanticId": URN + mid, "description": f"Synthetic oven {mid}.", "valueType": "Double", "unit": KNOWN("Cel"), "role": "measurement", "range": None}


SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-cmp27-oven", "version": "1.0.0", "members": [leaf("temp"), leaf("setpoint")]}
EQ = {"oven1": "syn-cmp27-oven1", "oven2": "syn-cmp27-oven2"}
TARGETS = {k: {"kind": "target-instance", "schemaVersion": "2.0.0", "id": eq, "version": "1.0.0", "equipmentInstanceId": eq,
               "label": f"Synthetic {k} (comparison fixture)", "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}
           for k, eq in EQ.items()}


def source(sid, set_key, site, eq, tag, vt, unit, stage):
    s = g23.source(sid, tag, vt, unit, stage=stage, eq=EQ[eq])
    s["access"].update(solutionInstanceRef=site, solutionName=NAMES[set_key]); s["evidenceRefs"] = EVIDENCE
    return s


SOURCES = {
    "a-temp": source("syn-cmp27-a-temp", "a", "syn-cmp27-site1", "oven1", "Oven1.Temp", "Double", KNOWN("Cel"), "already-engineered"),
    "a-sp": source("syn-cmp27-a-sp", "a", "syn-cmp27-site1", "oven1", "Oven1.Setpoint", "Double", KNOWN("Cel"), "already-engineered"),
    "a2-temp": source("syn-cmp27-a2-temp", "a", "syn-cmp27-site2", "oven2", "Oven1.Temp", "Double", KNOWN("Cel"), "already-engineered"),
    "b-reg": source("syn-cmp27-b-reg", "b", "syn-cmp27-site1", "oven1", "Ch1.Oven1.TempReg", "Int32", KNOWN("1"), "raw"),
}


def src(k): return {"kind": "source", "sourceRef": {"id": SOURCES[k]["id"], "version": "1.0.0"}}


GRAPHS = {"b-temp": {"kind": "value-graph", "schemaVersion": "2.17.0", "id": "syn-cmp27-b-temp", "version": "1.0.0", "equipmentInstanceId": EQ["oven1"],
                     "nodes": [{"nodeId": "temp", "op": "linear", "inputs": {"value": src("b-reg")}, "valueType": "Decimal", "unit": KNOWN("Cel"),
                                "evidenceRefs": EVIDENCE, "factor": "0.1", "offset": "0"}]}}


def mapping(mid, value, member, transform=()):
    return {"mappingId": mid, "valueRef": value, "memberPath": [{"kind": "member", "memberId": member}], "transform": list(transform),
            "outputUnit": KNOWN("Cel"), "invalidValuePolicy": "bad-quality", "evidenceRefs": EVIDENCE, "temporalPolicy": g23.TEMPORAL}


def mapping_set(name, eq, mappings):
    return {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": f"syn-cmp27-{name}", "version": "1.0.0", "equipmentInstanceId": EQ[eq],
            "targetInstanceRef": {"id": EQ[eq], "version": "1.0.0"}, "mappings": mappings}


GVAL = {"kind": "graph", "graphRef": {"id": GRAPHS["b-temp"]["id"], "version": "1.0.0"}, "nodeId": "temp"}
MAPPING_SETS = {
    "a-oven1": mapping_set("a-oven1", "oven1", [mapping("temp", src("a-temp"), "temp"), mapping("setpoint", src("a-sp"), "setpoint"),
                                             mapping("temp-int", src("a-temp"), "temp", (CAST_I,))]),
    "b-oven1": mapping_set("b-oven1", "oven1", [mapping("temp", GVAL, "temp", (CAST_D,)), mapping("temp-int", GVAL, "temp", (CAST_I,))]),
    "a-oven2": mapping_set("a-oven2", "oven2", [mapping("temp", src("a2-temp"), "temp")]),
}
WIRE = {"semantic.json": SEMANTIC, **{f"target-{k}.json": v for k, v in TARGETS.items()}, **{f"mapping-set-{k}.json": v for k, v in MAPPING_SETS.items()},
        **{f"source-{k}.json": v for k, v in SOURCES.items()}, **{f"graph-{k}.json": v for k, v in GRAPHS.items()}}


# ---- contexts and decisions ----
def context(member, definition):
    c = g23.context(member, definition)
    c["body"]["semanticDefinition"] = wpin(SEMANTIC); c["id"] = f"synthetic/cmp27/context-{member}"
    return stamp(c)


CONTEXTS = {"temp": context("temp", "Temperature inside the oven."), "setpoint": context("setpoint", "Temperature the oven is set to reach.")}
DECISIONS = {
    "a": [("temp-facts", "n.a-oven1-temp", "Oven1.Temp is read as Double in Cel."),
          ("temp-fit", "n.a-oven1-temp", "Oven1.Temp is the oven temperature the context describes."),
          ("sp-facts", "n.a-oven1-sp", "Oven1.Setpoint is read as Double in Cel."),
          ("sp-fit", "n.a-oven1-sp", "Oven1.Setpoint is the set temperature the context describes.")],
    "b": [("reg-facts", "n.b-oven1-reg", "Ch1.Oven1.TempReg is a raw Int32 count without unit."),
          ("temp-facts", "n.b-oven1-temp", "Ch1.Oven1.Temperature is published as Double in Cel."),
          ("temp-node", "n.b-oven1-temp", "Ch1.Oven1.Temperature is the register times 0.1; the graph's linear node carries the scale."),
          ("temp-fit", "n.b-oven1-temp", "Ch1.Oven1.Temperature is the oven temperature the context describes.")],
}


def decisions(key, snapshot):
    out, previous = {}, None
    for i, (name, tid, reason) in enumerate(DECISIONS[key]):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/cmp27/{key}-decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": "node", "id": tid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-b", "reason": reason, "decidedAt": f"2026-12-18T13:00:{i:02d}Z", "previousDecisionDigest": previous,
                            "evidenceRefs": ["synthetic oven notes"]}})
        out[name] = d; previous = d["digest"]
    return out


# ---- contracts ----
def by(d): return {"decisionRef": ref(d)}
def fact(target, field, value, considered, basis): return {"target": target, "field": field, "wireValue": value, "claimsConsidered": considered, "basis": basis}
def acct(n, a, why, d=None, gnode=None):
    x = {"nodeId": n, "account": a, "reason": why}
    if gnode: x["graphNodes"] = [{"graphId": GRAPHS["b-temp"]["id"], "nodeId": gnode}]
    if d: x["decisionRef"] = ref(d)
    return x
def role(cid, r, why): return {"claimId": cid, "role": r, "reason": why}


def contract(name, docs, endpoint, member, ms, mid, shape, source_key, graph_keys, facts, accounts, roles, fit, loss):
    s, b, p = (docs[f"{k}.json"] for k in DOCS)
    nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    binding = endpoint if shape == "source" else "n.b-oven1-reg"
    ms_doc = MAPPING_SETS[ms]
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[member]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": shape, "sources": [wpin(SOURCES[source_key])], "graphs": [wpin(GRAPHS[k]) for k in graph_keys],
                         "semanticDefinition": wpin(SEMANTIC), "targetInstance": wpin(TARGETS["oven2" if ms == "a-oven2" else "oven1"]), "mappingSet": wpin(ms_doc),
                         "mappingId": mid, "memberPath": [{"kind": "member", "memberId": member}]},
            "inputBindings": [{"sourceId": SOURCES[source_key]["id"], "nativeNodeId": binding}],
            "valueFacts": facts, "nodeAccounts": accounts, "claimAccounts": roles, "containedNodes": [], "inboundWrites": [], "policies": g23.FULL_POLICIES,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.7.0", "id": f"synthetic/cmp27/contract-{name}", "version": "1.0.0", "body": body})


def contracts(docs, ds):
    A, B = ds["a"], ds["b"]
    v = {}

    def tag(name, ms, key, endpoint, member, mid, facts_d, fit_d, unit_claim, addr_claim, out_t="Double", loss="none"):
        inp = {"kind": "input", "sourceId": SOURCES[key]["id"]}; d = by(facts_d)
        facts = [fact(inp, "valueType", "Double", [], d), fact(inp, "unit", "Cel", [unit_claim], d),
                 fact({"kind": "output"}, "valueType", out_t, [], d), fact({"kind": "output"}, "unit", "Cel", [], d)]
        return ("a", contract(name, docs["a"], endpoint, member, ms, mid, "source", key, [], facts,
                              [acct(endpoint, "source-input", "read as the published tag"), acct("n.a-plc", "computed-by-product", "the product reads the PLC")],
                              [role(unit_claim, "unit", "published unit"), role(addr_claim, "address", "register address"), role("c.a-plc-address", "address", "PLC address")],
                              {"status": "confirmed", "decisionRef": ref(fit_d)}, loss))

    v["a-temp"] = tag("a-temp", "a-oven1", "a-temp", "n.a-oven1-temp", "temp", "temp", A["temp-facts"], A["temp-fit"], "c.a-oven1-temp-unit", "c.a-oven1-temp-address")
    v["a-setpoint"] = tag("a-setpoint", "a-oven1", "a-sp", "n.a-oven1-sp", "setpoint", "setpoint", A["sp-facts"], A["sp-fit"], "c.a-oven1-sp-unit", "c.a-oven1-sp-address")
    v["a-temp-int"] = tag("a-temp-int", "a-oven1", "a-temp", "n.a-oven1-temp", "temp", "temp-int", A["temp-facts"], A["temp-fit"], "c.a-oven1-temp-unit", "c.a-oven1-temp-address",
                          out_t="Int32", loss="lossy")
    v["a-temp-oven2"] = tag("a-temp-oven2", "a-oven2", "a2-temp", "n.a-oven1-temp", "temp", "temp", A["temp-facts"], A["temp-fit"], "c.a-oven1-temp-unit", "c.a-oven1-temp-address")

    def reg(name, mid, out_t, fit, loss):
        inp = {"kind": "input", "sourceId": SOURCES["b-reg"]["id"]}; dr, dt = by(B["reg-facts"]), by(B["temp-facts"])
        facts = [fact(inp, "valueType", "Int32", [], dr), fact(inp, "unit", "1", [], dr),
                 fact({"kind": "output"}, "valueType", out_t, [], dt), fact({"kind": "output"}, "unit", "Cel", ["c.b-oven1-temp-unit"], dt)]
        return ("b", contract(name, docs["b"], "n.b-oven1-temp", "temp", "b-oven1", mid, "graph", "b-reg", ["b-temp"], facts,
                              [acct("n.b-oven1-temp", "represented-by-graph", "the linear node is the scale", B["temp-node"], "temp"),
                               acct("n.b-oven1-reg", "source-input", "read as the raw register"), acct("n.b-ch1", "computed-by-product", "the product reads the channel")],
                              [role("c.b-oven1-temp-scale", "scale", "the product's scale"), role("c.b-oven1-temp-unit", "unit", "published unit"),
                               role("c.b-oven1-reg-address", "address", "register address"), role("c.b-ch1-address", "address", "channel address")],
                              fit, loss))

    v["b-temp"] = reg("b-temp", "temp", "Double", {"status": "confirmed", "decisionRef": ref(B["temp-fit"])}, "lossy")
    v["b-temp-unknown-fit"] = reg("b-temp-unknown-fit", "temp", "Double", {"status": "unknown"}, "lossy")
    v["b-temp-int"] = reg("b-temp-int", "temp-int", "Int32", {"status": "confirmed", "decisionRef": ref(B["temp-fit"])}, "lossy")
    return v


SIDE = {"a": "set-oven-tag", "b": "set-oven-register"}
PAIRS = [("converge", "a-temp", "b-temp"), ("converge-one-confirmed", "a-temp", "b-temp-unknown-fit"), ("different-output", "a-temp", "b-temp-int"),
         ("same-tag-other-equipment", "a-temp", "a-temp-oven2"), ("other-member", "a-setpoint", "b-temp"), ("same-contract", "b-temp", "b-temp"),
         ("register-double-and-int", "b-temp", "b-temp-int"),
         ("both-int-outputs", "a-temp-int", "b-temp-int")]


def files():
    out, docs, ds = {}, {"a": set_a(), "b": set_b()}, {}
    for k in docs:
        ds[k] = decisions(k, docs[k]["interpretation-snapshot.json"])
        for name, d in docs[k].items(): out[f"{SIDE[k]}/{name}"] = raw(d)
        out[f"decisions-{k}.json"] = raw(list(ds[k].values()))
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    v = contracts(docs, ds); entry = {}
    for n, (k, d) in v.items():
        out[f"contracts/{n}.json"] = raw(d)
        entry[n] = {"contract": f"contracts/{n}.json", "set": SIDE[k], "decisions": f"decisions-{k}.json",
                    "context": f"contexts/{d['body']['assembly']['memberPath'][0]['memberId']}.json"}
    old = {"contract": "../generation-contract-2.4.0/valid/temp.json", "set": "../generation-contract-2.4.0/set", "decisions": "../generation-contract-2.4.0/decisions.json",
           "context": "../generation-contract-2.4.0/contexts/temp.json", "wire": "../generation-contract-2.4.0/wire/manifest.json"}
    pairs = [{"pair": p, "a": entry[x], "b": entry[y]} for p, x, y in PAIRS] + [{"pair": "version-2-4-0", "a": entry["a-temp"], "b": old}]
    out["pairs.json"] = raw({"note": "Synthetic SI02 pairs. Each side names its editor 2.7.0 contract (2.4.0 in the version case), snapshot set, review decisions and "
                             "context, and uses wire/manifest.json unless it names another. Each side is checked first, then the pair is compared. "
                             "Expected results are in oracle.json.", "pairs": pairs})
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
