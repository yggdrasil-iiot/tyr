"""Synthetic fixtures for editor 2.6.0 generation contracts (record-mapping shape).

Written by Tyr: one mapping template and one wire record mapping 2.22.0 over the synthetic-calc-like set of the 2.4.0
fixtures. The template has six members: a pressure drop read from two common solution-tag inputs, a temperature read
directly from a common solution-tag input, a row field, a mix of a common input and a row field, a common constant and
a common PLC register. Also: record variants, 2.3.0 contexts that pin the element semantic definition, contracts and
refused variants. The snapshot set and review decisions are those of fixtures/solution-intake/generation-contract-2.4.0.
`--check` fails when a generated file is out of date. Expected results live in oracle.json, written separately from
RULES.md and these files.
"""
import copy, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii
import generate_generation_contracts_23 as g23
import generate_generation_contracts_24 as g24
import mapping_templates as mt
import record_mappings as rm

OUT = R/"fixtures/solution-intake/generation-contract-2.6.0"
SET_REL = "../generation-contract-2.4.0/set"
DECISIONS_REL = "../generation-contract-2.4.0/decisions.json"
raw, wpin, ref, stamp = g23.raw, g23.wpin, g23.ref, g23.stamp
S, G, KNOWN, EQ = g24.SOURCES, g24.GRAPHS, g23.KNOWN, g24.EQ
AT = "2026-12-18T15:00:00Z"
EVIDENCE = g24.EVIDENCE
CAST = g24.CAST
TEMP = g24.source("syn-c-temp", "Line1.Temp", "Double", KNOWN("Cel"), "already-engineered")
BASELINE = {"kind": "source-definition", "schemaVersion": "2.7.0", "id": "syn-c-baseline", "version": "1.0.0", "sourceKind": "constant", "accessMode": "read",
            "equipmentInstanceId": EQ, "connectionProfileRef": None, "accessProfileRef": "constant-v1", "status": "ready", "rawAddressText": "constant:syn-c-baseline",
            "addressRadix": None, "access": {"kind": "constant", "value": "100"}, "rawRepresentation": {"mode": "typed", "valueType": "Double"},
            "inputStage": "already-engineered", "unit": KNOWN("kPa"), "evidenceRefs": EVIDENCE, "viewOf": None}
PLC = g23.plc_source("syn-c-plc-press", EQ, KNOWN("kPa"))
PLC["evidenceRefs"] = EVIDENCE
COMMON = [S["in"], S["out"], TEMP, BASELINE, PLC]
PROTO = {S["in"]["id"]: "proto-inlet", S["out"]["id"]: "proto-outlet", TEMP["id"]: "proto-temp", BASELINE["id"]: "proto-baseline", PLC["id"]: "proto-plc"}
ROW_PROTO = "proto-target"
ROW_FIELD = {"fieldId": "target", "name": "target", "valueType": "Double", "unit": KNOWN("kPa"), "inputStage": "raw", "nullable": False}
KEY_FIELD = {"fieldId": "asset", "name": "asset", "valueType": "String", "unit": {"status": "not-applicable"}, "inputStage": "already-engineered", "nullable": False}


def member(mid, unit, description):
    return {"memberId": mid, "name": mid, "semanticId": "urn:tyr:concept:syn-calc." + mid, "description": description, "valueType": "Double", "unit": KNOWN(unit),
            "role": "measurement", "range": None}


MODEL = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-calc-record-model", "version": "1.0.0", "members": [
    member("press-drop", "kPa", "Synthetic pressure drop, inlet minus outlet"), member("temp", "Cel", "Synthetic line temperature"),
    member("target", "kPa", "Synthetic per-row target pressure"), member("gap", "kPa", "Synthetic inlet minus per-row target"),
    member("baseline", "kPa", "Synthetic constant baseline"), member("plc-press", "kPa", "Synthetic PLC register pressure")]}


def pref(pid): return {"kind": "source", "sourceRef": {"id": pid, "version": "1.0.0"}}
def gref(gid, nid): return {"kind": "graph", "graphRef": {"id": gid, "version": "1.0.0"}, "nodeId": nid}
def node(nid, op, inputs, vt="Decimal", unit="kPa"): return {"nodeId": nid, "op": op, "inputs": inputs, "valueType": vt, "unit": KNOWN(unit), "evidenceRefs": []}
def graph(gid, nodes): return {"kind": "value-graph", "schemaVersion": "2.17.0", "id": gid, "version": "1.0.0", "equipmentInstanceId": EQ, "nodes": nodes}


def tmapping(mid, value_ref, memberid, unit, transform=(CAST,)):
    return {"mappingId": mid, "valueRef": value_ref, "memberPath": [{"kind": "member", "memberId": memberid}], "transform": list(transform),
            "outputUnit": KNOWN(unit), "invalidValuePolicy": "bad-quality", "evidenceRefs": []}


def row_signature(): return {"rawRepresentation": {"valueType": ROW_FIELD["valueType"]}, "unit": ROW_FIELD["unit"], "inputStage": ROW_FIELD["inputStage"], "fixedArray": None}


def template():
    slots = [{"slotId": "input-1", "label": "Inlet pressure", "sourceRef": {"id": "proto-inlet", "version": "1.0.0"}, "signature": mt.signature(S["in"])},
             {"slotId": "input-2", "label": "Outlet pressure", "sourceRef": {"id": "proto-outlet", "version": "1.0.0"}, "signature": mt.signature(S["out"])},
             {"slotId": "input-3", "label": "Temperature", "sourceRef": {"id": "proto-temp", "version": "1.0.0"}, "signature": mt.signature(TEMP)},
             {"slotId": "input-4", "label": "Target pressure", "sourceRef": {"id": ROW_PROTO, "version": "1.0.0"}, "signature": row_signature()},
             {"slotId": "input-5", "label": "Baseline", "sourceRef": {"id": "proto-baseline", "version": "1.0.0"}, "signature": mt.signature(BASELINE)},
             {"slotId": "input-6", "label": "PLC pressure", "sourceRef": {"id": "proto-plc", "version": "1.0.0"}, "signature": mt.signature(PLC)}]
    graphs = [graph("rec-common", [node("out", "identity", {"value": pref("proto-outlet")}, vt="Double")]),
              graph("rec-drop", [node("drop", "subtract", {"left": pref("proto-inlet"), "right": gref("rec-common", "out")})]),
              graph("rec-gap", [node("gap", "subtract", {"left": pref("proto-inlet"), "right": pref(ROW_PROTO)})])]
    mapping = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-calc-record-mapping", "version": "1.0.0", "equipmentInstanceId": EQ,
               "targetInstanceRef": {"id": EQ, "version": "1.0.0"}, "mappings": [
        tmapping("drop", gref("rec-drop", "drop"), "press-drop", "kPa"), tmapping("temp", pref("proto-temp"), "temp", "Cel", ()),
        tmapping("target", pref(ROW_PROTO), "target", "kPa", ()), tmapping("gap", gref("rec-gap", "gap"), "gap", "kPa"),
        tmapping("baseline", pref("proto-baseline"), "baseline", "kPa", ()), tmapping("plc-press", pref("proto-plc"), "plc-press", "kPa")]}
    target = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": EQ, "version": "1.0.0", "equipmentInstanceId": EQ, "semanticDefinitionRef": {"id": MODEL["id"], "version": "1.0.0"},
              "label": "Synthetic calc Line1", "evidenceRefs": []}
    return {"kind": "mapping-template", "schemaVersion": "2.19.0", "id": "syn-calc-record-kit", "version": "1.0.0", "label": "Synthetic calc record kit",
            "description": "Synthetic template for record generation contract fixtures", "reason": "fixture", "authoredBy": "synthetic-author", "authoredAt": AT,
            "previousTemplateRef": None, "slots": slots, "model": mt.clean(MODEL), "target": target, "graphs": graphs, "mapping": mapping}


TEMPLATE = template()


def record(rid="syn-calc-record", tamper=None, template_ref=None):
    common = [("input-1", S["in"]), ("input-2", S["out"]), ("input-3", TEMP), ("input-5", BASELINE), ("input-6", PLC)]
    r = {"kind": "record-mapping", "schemaVersion": "2.22.0", "id": rid, "version": "1.0.0", "label": "Synthetic calc rows", "equipmentInstanceId": EQ,
         "templateRef": template_ref or mt.pin(TEMPLATE), "semanticDefinitionRef": {"id": MODEL["id"], "version": "1.0.0"}, "previousMappingRef": None,
         "resultSchema": {"id": "syn-calc-rows", "version": "1.0.0", "providerRef": "synthetic-db", "valueKey": "calc-rows", "query": {"language": "none", "text": None},
                          "fields": [KEY_FIELD, ROW_FIELD], "keyFields": ["asset"], "unknownFields": "reject"},
         "bindings": [{"slotId": "input-4", "fieldId": "target", "nullPolicy": "reject", "defaultValue": None}],
         "commonBindings": [{"slotId": slot, "sourceRef": mt.pin(s)} for slot, s in common],
         "commonSources": [copy.deepcopy(s) for _, s in common],
         "commonPolicy": {"mode": "single-virtual-frame", "maxAgeMs": 1000, "maxSkewMs": 500, "uncertainInput": "propagate"}, "rowErrorPolicy": "reject-all",
         "output": {"mode": "array", "zeroPolicy": "empty", "manyPolicy": "all", "maxRows": 16, "order": "canonical-key-utf8"}, "selection": {"kind": "all", "key": []},
         "authoredBy": "synthetic-author", "authoredAt": AT, "reason": "Synthetic record fixture",
         "provenance": {"origin": "synthetic", "capturedAt": AT, "note": "Offline only"}, "evidenceRefs": []}
    r["evidenceRefs"] = [{"artifactId": rm.evidence_id(r), "locator": {"kind": "text-line", "line": 1}}]
    if tamper: tamper(r)
    return r


RECORD = record()


def _bad_ref(r): r["templateRef"] = dict(r["templateRef"], sha256="0" * 64)
def _tampered(r): r["commonSources"][0]["rawAddressText"] = "solution-tag:Line1.PressInChanged"


def _v2_20(r):
    for k in ("commonBindings", "commonSources", "commonPolicy", "rowErrorPolicy"): r.pop(k)
    r["schemaVersion"] = "2.20.0"; r["output"] = {"mode": "object", "zeroPolicy": "reject", "manyPolicy": "reject", "maxRows": 1, "order": "canonical-key-utf8"}


RECORDS = {"record": RECORD, "record-bad-ref": record("syn-calc-record-bad-ref", _bad_ref), "record-tampered": record("syn-calc-record-tampered", _tampered),
           "record-2-20-0": record("syn-calc-record-v220", _v2_20)}
GEN = rm.compile(RECORD, TEMPLATE, None)["generated"]
GEN_MODEL = next(d for d in GEN if d["kind"] == "semantic-definition")
GEN_MAPPINGS = {m["memberPath"][0]["memberId"]: m["mappingId"] for m in next(d for d in GEN if d["kind"] == "mapping-set")["mappings"]}
GEN_GRAPH = {d["nodes"][0]["nodeId"]: d["id"] for d in GEN if d["kind"] == "value-graph"}  # first node id -> generated graph id
OLD_GRAPH = {"syn-calc-drop": GEN_GRAPH["drop"], "syn-calc-common": GEN_GRAPH["out"]}
WIRE = {"template.json": TEMPLATE, "model.json": MODEL, "model-other.json": g24.SEMANTIC, **{f"{k}.json": v for k, v in RECORDS.items()}}


def context(member, definition, model=MODEL):
    c = g23.context(member, definition)
    c["body"]["semanticDefinition"] = wpin(model); c["id"] = f"synthetic/gc26/context-{member}"
    return stamp(c)


CONTEXTS = {"press-drop": context("press-drop", "Pressure drop across Line1's filter, inlet minus outlet."), "temp": context("temp", "Temperature of Line1."),
            "target": context("target", "Target pressure of one row."), "gap": context("gap", "Inlet pressure minus the row's target."),
            "baseline": context("baseline", "Constant baseline pressure."), "plc-press": context("plc-press", "Pressure read from the PLC register."),
            "press-drop-generated-model": context("press-drop", "Pressure drop across Line1's filter, inlet minus outlet.", GEN_MODEL)}
CONTEXTS["press-drop-generated-model"]["id"] = "synthetic/gc26/context-press-drop-generated-model"
stamp(CONTEXTS["press-drop-generated-model"])
POLICIES = {"selection": g23.pol("referenced", "selection"), "condition": g23.pol("not-applicable", "no condition"),
            "time": g23.pol("referenced", "commonPolicy"), "error": g23.pol("referenced", "invalidValuePolicy"), "quality": g23.pol("referenced", "commonPolicy")}
fact, acct, by, OUT_T = g24.fact, g24.acct, g24.by, g24.OUT_T


# Member classes written from the template above (which slots each member reads), not computed by the checker.
CLASSES = {"press-drop": ("common-solution-tag", [S["in"]["id"], S["out"]["id"]], []), "temp": ("common-solution-tag", [TEMP["id"]], []),
           "target": ("row", [], ["target"]), "gap": ("mixed", [S["in"]["id"]], ["target"]),
           "baseline": ("common-other", [BASELINE["id"]], []), "plc-press": ("common-other", [PLC["id"]], [])}
ACCOUNTS = sorted(({"mappingId": GEN_MAPPINGS[k], "memberPath": [{"kind": "member", "memberId": k}], "class": c, "commonSources": sorted(cs), "rowFields": rf}
                   for k, (c, cs, rf) in CLASSES.items()), key=lambda x: x["mappingId"])


def contract(name, endpoint, member, bindings, facts, accounts, policies, fit, loss, docs, context_key=None):
    s, b, p = docs["interpretation-snapshot.json"], docs["source-bundle.json"], docs["interpretation-profile.json"]
    nd = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[context_key or member]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": nd["namespace"], "nativeId": nd["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": "record-mapping", "recordMapping": wpin(RECORD), "template": wpin(TEMPLATE), "semanticDefinition": wpin(MODEL),
                         "mappingId": GEN_MAPPINGS[member], "memberPath": [{"kind": "member", "memberId": member}], "memberAccounts": copy.deepcopy(ACCOUNTS)},
            "inputBindings": [{"sourceId": sid, "nativeNodeId": n} for sid, n in bindings],
            "valueFacts": facts, "nodeAccounts": accounts, "containedNodes": [], "inboundWrites": [], "policies": policies,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.6.0", "id": f"synthetic/gc26/contract-{name}", "version": "1.0.0", "body": body})


def valid(docs, ds):
    v24 = g24.valid(docs, ds)["drop"]["body"]
    accounts = copy.deepcopy(v24["nodeAccounts"])
    for x in accounts:
        for gn in x.get("graphNodes", []): gn["graphId"] = OLD_GRAPH[gn["graphId"]]
    drop = contract("drop", "n.c-drop", "press-drop", [(S["in"]["id"], "n.c-in"), (S["out"]["id"], "n.c-out")],
                    copy.deepcopy(v24["valueFacts"]), accounts, POLICIES, copy.deepcopy(v24["businessFit"]), "lossy", docs)
    temp = contract("temp", "n.c-temp", "temp", [(TEMP["id"], "n.c-temp")],
                    [fact({"kind": "input", "sourceId": TEMP["id"]}, "valueType", "Double", ["c.c-temp-raw-type"], by(ds["temp-type"])),
                     fact({"kind": "input", "sourceId": TEMP["id"]}, "unit", "Cel", ["c.c-temp-unit"], {"claimIds": ["c.c-temp-unit"]}),
                     fact(OUT_T, "valueType", "Double", [], by(ds["temp-type"])),
                     fact(OUT_T, "unit", "Cel", [], by(ds["temp-type"]))],
                    [acct("n.c-temp", "source-input", "read as Line1.Temp, already scaled by the product"),
                     acct("n.c-temp-raw", "computed-by-product", "the product scales the raw register"),
                     acct("n.c-plc", "computed-by-product", "the product reads the PLC")],
                    POLICIES, {"status": "confirmed", "decisionRef": ref(ds["temp-fit"])}, "unknown", docs)
    return {"drop": drop, "temp": temp}


def variants(v):
    out = []

    def var(name, base, change):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d["body"]); out.append((name, base, stamp(d)))

    def asm(**kw):
        return lambda b: b["assembly"].update(**kw)

    def other_member(member):
        def f(b):
            b["assembly"].update(mappingId=GEN_MAPPINGS[member], memberPath=[{"kind": "member", "memberId": member}])
            b["semanticContextRef"] = dict(ref(CONTEXTS[member]), contractVersion="2.3.0")
        return f

    def accounts(change):
        def f(b): change(b["assembly"]["memberAccounts"])
        return f

    def policy(name, p):
        def f(b): b["policies"][name] = p
        return f

    out.append(("version-2-5-0", "drop", None))
    var("record-2-20-0", "drop", asm(recordMapping=wpin(RECORDS["record-2-20-0"])))
    var("template-ref-mismatch", "drop", asm(recordMapping=wpin(RECORDS["record-bad-ref"])))
    var("other-semantic-definition", "drop", asm(semanticDefinition=wpin(g24.SEMANTIC)))
    var("common-source-tampered", "drop", asm(recordMapping=wpin(RECORDS["record-tampered"])))
    var("record-bytes-changed", "drop", asm(recordMapping=dict(wpin(RECORD), sha256="1" * 64)))
    var("context-pins-generated-model", "drop", lambda b: b.update(semanticContextRef=dict(ref(CONTEXTS["press-drop-generated-model"]), contractVersion="2.3.0")))
    var("member-accounts-missing", "drop", accounts(lambda xs: xs.pop(0)))
    var("member-accounts-misclassified", "drop", accounts(lambda xs: next(x for x in xs if x["class"] == "mixed").update({"class": "common-solution-tag"})))
    var("row-member", "temp", other_member("target"))
    var("mixed-member", "drop", other_member("gap"))
    var("constant-member", "temp", other_member("baseline"))
    var("plc-member", "temp", other_member("plc-press"))
    var("selection-not-applicable", "drop", policy("selection", g23.pol("not-applicable", "one source, no record")))
    var("time-references-temporal-policy", "drop", policy("time", g23.pol("referenced", "temporalPolicy")))
    var("loss-none", "temp", lambda b: b.update(interpretationLoss="none"))
    return out


CONTEXT_OF = {"drop": "press-drop", "temp": "temp"}
CASE_CONTEXT = {"row-member": "target", "mixed-member": "gap", "constant-member": "baseline", "plc-member": "plc-press",
                "context-pins-generated-model": "press-drop-generated-model"}


def files():
    docs = g24.calc_set(); s = docs["interpretation-snapshot.json"]
    ds = g24.decisions(s); v = valid(docs, ds); out = {}
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    cases = [{"case": n, "contract": f"valid/{n}.json", "context": f"contexts/{CONTEXT_OF[n]}.json"} for n in v]
    for n, doc in v.items(): out[f"valid/{n}.json"] = raw(doc)
    for name, base, doc in variants(v):
        if doc is None:
            cases.append({"case": name, "contract": "../generation-contract-2.5.0/valid/drop.json", "context": "contexts/press-drop.json"}); continue
        out[f"refused/{name}.json"] = raw(doc)
        cases.append({"case": name, "contract": f"refused/{name}.json", "context": f"contexts/{CASE_CONTEXT.get(name, CONTEXT_OF[base])}.json"})
    out["cases.json"] = raw({"note": "Synthetic editor 2.6.0 generation-contract cases (record-mapping shape). Every case uses the snapshot set "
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
