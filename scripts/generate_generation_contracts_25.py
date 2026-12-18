"""Synthetic fixtures for editor 2.5.0 generation contracts (template-application shape).

Written by Tyr: one mapping template over the synthetic-calc-like set of the 2.4.0 fixtures (inlet, outlet and
temperature slots; a pressure-drop graph and a direct temperature mapping), its applications, 2.3.0 contexts that pin
the generated semantic definition, contracts and refused variants. The snapshot set and review decisions are those of
fixtures/solution-intake/generation-contract-2.4.0. `--check` fails when a generated file is out of date. Expected
results live in oracle.json, written separately from RULES.md and these files.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
import generate_generation_contracts_24 as g24
import mapping_templates as mt

OUT = R/"fixtures/solution-intake/generation-contract-2.5.0"
SET_REL = "../generation-contract-2.4.0/set"
DECISIONS_REL = "../generation-contract-2.4.0/decisions.json"
raw, wpin, ref, stamp = g23.raw, g23.wpin, g23.ref, g23.stamp
S, G, KNOWN = g24.SOURCES, g24.GRAPHS, g23.KNOWN
AT = "2026-12-18T12:00:00Z"
TEMP = g24.source("syn-c-temp", "Line1.Temp", "Double", KNOWN("Cel"), "already-engineered")
PROTO = {S["in"]["id"]: "proto-inlet", S["out"]["id"]: "proto-outlet", TEMP["id"]: "proto-temp"}


def proto(doc):
    d = copy.deepcopy(doc)
    mt.walk(d, lambda p, k, v: (p.__setitem__(k, []) or True) if k == "evidenceRefs" else False)
    mt.walk(d, lambda p, k, v: (p.__setitem__(k, {"id": PROTO[v["id"]], "version": "1.0.0"}) or True) if k == "sourceRef" and v["id"] in PROTO else False)
    return d


def template():
    slots = [{"slotId": f"input-{i}", "label": label, "sourceRef": {"id": PROTO[s["id"]], "version": "1.0.0"}, "signature": mt.signature(s)}
             for i, (label, s) in enumerate((("Inlet pressure", S["in"]), ("Outlet pressure", S["out"]), ("Temperature", TEMP)), 1)]
    mapping = proto(g24.MAPPING_SET)
    mapping["mappings"] = [x for x in mapping["mappings"] if x["mappingId"] == "drop"] + [
        {"mappingId": "temp", "valueRef": {"kind": "source", "sourceRef": {"id": "proto-temp", "version": "1.0.0"}}, "memberPath": [{"kind": "member", "memberId": "temp"}],
         "transform": [], "outputUnit": KNOWN("Cel"), "invalidValuePolicy": "bad-quality", "evidenceRefs": [], "temporalPolicy": g23.TEMPORAL}]
    return {"kind": "mapping-template", "schemaVersion": "2.19.0", "id": "syn-calc-line-kit", "version": "1.0.0", "label": "Synthetic calc line kit",
            "description": "Synthetic template for generation contract fixtures", "reason": "fixture", "authoredBy": "synthetic-author", "authoredAt": AT,
            "previousTemplateRef": None, "slots": slots, "model": proto(g24.SEMANTIC), "target": proto(g24.TARGET),
            "graphs": [proto(G["drop"]), proto(G["common"])], "mapping": mapping}


TEMPLATE = template()


def application(app_id, outlet=S["out"], tamper=None, template_ref=None):
    a = {"kind": "template-application", "schemaVersion": "2.19.0", "id": f"application-{app_id}-r1", "version": "1.0.0", "applicationId": app_id, "revision": 1,
         "previousApplicationRef": None, "templateRef": template_ref or mt.pin(TEMPLATE), "equipmentInstanceId": g24.EQ, "targetLabel": "Synthetic calc Line1",
         "bindings": [{"slotId": "input-1", "sourceRef": {"id": S["in"]["id"], "version": "1.0.0"}}, {"slotId": "input-2", "sourceRef": {"id": outlet["id"], "version": "1.0.0"}},
                      {"slotId": "input-3", "sourceRef": {"id": TEMP["id"], "version": "1.0.0"}}],
         "sourceSnapshots": [S["in"], outlet, TEMP], "authoredBy": "synthetic-author", "authoredAt": AT, "generated": [{}, {}, {}]}
    try: a["generated"] = mt.materialize(TEMPLATE, a)
    except ValueError: a["generated"] = copy.deepcopy(APPS["line1"]["generated"]) if "line1" in APPS else a["generated"]
    if tamper: tamper(a)
    return a


APPS = {}
APPS["line1"] = application("line1")
APPS["bad-ref"] = application("line1-bad-ref", template_ref=dict(mt.pin(TEMPLATE), sha256="0" * 64))
def _drift(a):
    g = next(d for d in a["generated"] if d["kind"] == "value-graph" and any(n["op"] == "subtract" for n in d["nodes"]))
    g["nodes"][0]["op"] = "add"
APPS["drift"] = application("line1-drift", tamper=_drift)
APPS["incompatible"] = application("line1-incompatible", outlet=S["in-raw"])
WIRE = {"template.json": TEMPLATE, **{f"application-{k}.json": v for k, v in APPS.items()}}

GEN = APPS["line1"]["generated"]
MODEL = next(d for d in GEN if d["kind"] == "semantic-definition")
GRAPH_ID = {d["nodes"][0]["nodeId"]: d["id"] for d in GEN if d["kind"] == "value-graph"}  # "drop" -> its generated graph
MAPPING_ID = {m["memberPath"][0]["memberId"]: m["mappingId"] for m in next(d for d in GEN if d["kind"] == "mapping-set")["mappings"]}


def context(member, definition):
    c = g23.context(member, definition)
    c["body"]["semanticDefinition"] = wpin(MODEL); c["id"] = f"synthetic/gc25/context-{member}"
    return stamp(c)


CONTEXTS = {"press-drop": context("press-drop", "Pressure drop across Line1's filter, inlet minus outlet."), "temp": context("temp", "Temperature of Line1.")}


def by(d): return {"decisionRef": ref(d)}
fact, acct, inp, OUT_T = g24.fact, g24.acct, g24.inp, g24.OUT_T


def contract(name, endpoint, member, app, bindings, facts, accounts, policies, fit, loss, docs):
    s, b, p = docs["interpretation-snapshot.json"], docs["source-bundle.json"], docs["interpretation-profile.json"]
    nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[member]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": "template-application", "template": wpin(TEMPLATE), "application": wpin(APPS[app]), "mappingId": MAPPING_ID[member],
                         "memberPath": [{"kind": "member", "memberId": member}]},
            "inputBindings": [{"sourceId": sid, "nativeNodeId": n} for sid, n in bindings],
            "valueFacts": facts, "nodeAccounts": accounts, "containedNodes": [], "inboundWrites": [], "policies": policies,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.5.0", "id": f"synthetic/gc25/contract-{name}", "version": "1.0.0", "body": body})


def valid(docs, ds):
    v24 = g24.valid(docs, ds)["drop"]["body"]
    accounts = copy.deepcopy(v24["nodeAccounts"])
    for x in accounts:
        for gn in x.get("graphNodes", []): gn["graphId"] = GRAPH_ID["drop"]
    drop = contract("drop", "n.c-drop", "press-drop", "line1", [(S["in"]["id"], "n.c-in"), (S["out"]["id"], "n.c-out")],
                    copy.deepcopy(v24["valueFacts"]), accounts, g23.FULL_POLICIES, copy.deepcopy(v24["businessFit"]), "lossy", docs)
    temp = contract("temp", "n.c-temp", "temp", "line1", [(TEMP["id"], "n.c-temp")],
                    [fact({"kind": "input", "sourceId": TEMP["id"]}, "valueType", "Double", ["c.c-temp-raw-type"], by(ds["temp-type"])),
                     fact({"kind": "input", "sourceId": TEMP["id"]}, "unit", "Cel", ["c.c-temp-unit"], {"claimIds": ["c.c-temp-unit"]}),
                     fact(OUT_T, "valueType", "Double", [], by(ds["temp-type"])),
                     fact(OUT_T, "unit", "Cel", [], by(ds["temp-type"]))],
                    [acct("n.c-temp", "source-input", "read as Line1.Temp, already scaled by the product"),
                     acct("n.c-temp-raw", "computed-by-product", "the product scales the raw register"),
                     acct("n.c-plc", "computed-by-product", "the product reads the PLC")],
                    g23.FULL_POLICIES, {"status": "confirmed", "decisionRef": ref(ds["temp-fit"])}, "none", docs)
    return {"drop": drop, "temp": temp}


def variants(v, ds):
    out = []

    def var(name, base, change, context=None):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d["body"]); out.append((name, base, stamp(d), context))

    def put(*pv):
        *path, value = pv
        def f(b):
            t = b
            for k in path[:-1]: t = t[k]
            t[path[-1]] = value
        return f

    out.append(("version-2-4-0", "drop", None, None))
    var("template-ref-mismatch", "drop", put("assembly", "application", wpin(APPS["bad-ref"])))
    var("materialization-drift", "drop", put("assembly", "application", wpin(APPS["drift"])))
    var("slot-incompatible", "drop", put("assembly", "application", wpin(APPS["incompatible"])))
    var("template-bytes-changed", "drop", put("assembly", "template", dict(wpin(TEMPLATE), sha256="1" * 64)))
    var("context-pins-standalone-model", "drop", lambda b: b.update(semanticContextRef=dict(ref(g24.CONTEXTS["press-drop"]), contractVersion="2.3.0")), context="2.4.0")
    var("prototype-mapping-id", "drop", put("assembly", "mappingId", "drop"))
    var("prototype-graph-id", "drop", lambda b: [gn.update(graphId="syn-calc-drop") for x in b["nodeAccounts"] for gn in x.get("graphNodes", [])])
    var("member-path-other", "drop", put("assembly", "memberPath", [{"kind": "member", "memberId": "temp"}]))
    var("direct-input-not-source-input", "temp", lambda b: b["nodeAccounts"][0].update(account="computed-by-product"))
    var("direct-input-binding-raw", "temp", put("inputBindings", [{"sourceId": TEMP["id"], "nativeNodeId": "n.c-temp-raw"}]))
    var("loss-none-over-lossy", "drop", put("interpretationLoss", "none"))
    return out


def files():
    docs = g24.calc_set(); s = docs["interpretation-snapshot.json"]
    ds = g24.decisions(s); v = valid(docs, ds); out = {}
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    member = {"drop": "press-drop", "temp": "temp"}
    cases = [{"case": n, "contract": f"valid/{n}.json", "context": f"contexts/{member[n]}.json"} for n in v]
    for n, doc in v.items(): out[f"valid/{n}.json"] = raw(doc)
    for name, base, doc, ctx in variants(v, ds):
        context = f"../generation-contract-2.4.0/contexts/{member[base]}.json" if ctx == "2.4.0" else f"contexts/{member[base]}.json"
        if doc is None:
            cases.append({"case": name, "contract": f"../generation-contract-2.4.0/valid/{base}.json", "context": context}); continue
        out[f"refused/{name}.json"] = raw(doc)
        cases.append({"case": name, "contract": f"refused/{name}.json", "context": context})
    out["cases.json"] = raw({"note": "Synthetic editor 2.5.0 generation-contract cases (template-application shape). Every case uses the snapshot set "
                             + SET_REL + ", the decisions " + DECISIONS_REL + ", wire/manifest.json and no earlier context. Expected results are in oracle.json.",
                             "set": SET_REL, "decisions": DECISIONS_REL, "cases": cases})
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
