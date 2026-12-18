"""SI02 on Tyr's side: how two editor 2.7.0 generation contracts relate when they may express the same meaning.

Two virtual formats can describe one value: one product publishes an engineered tag, another a raw register that a graph
scales. Each contract keeps its own snapshot, native node and wire pins; nothing is merged. This function only says
whether the two are candidates for the same input: the same semantic definition, member path, semantic context and
target instance (so the same equipment), and a static fit on both sides (so both outputs are the member's type and unit). How each
side reaches that value (input stage, graph ops, cast steps, representation) is listed as information and not judged:
without comparing coefficients, a judgement would always be unknown. A merge stays a reviewer's explicit decision.

Both contracts must already have passed `check_generation_contract_27`; their results are passed in. The function opens
no file and the result does not depend on the order of the two contracts.
"""
import interpretation_contracts_23 as c23
import interpretation_contracts_24 as c24
from interpretation_intake import Violation

VERSION = "2.7.0"
KEY = ("semanticDefinition", "memberPath", "semanticContext", "targetInstance", "equipment")


def _pin(p): return {k: p[k] for k in ("id", "version", "sha256")}


def _output(b):
    facts = {f["field"]: f["wireValue"] for f in b["valueFacts"] if f["target"]["kind"] == "output"}
    return {"valueType": facts["valueType"], "unit": facts["unit"]}


def _side(contract, result, wire):
    if contract.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(contract.get("contractVersion")))
    b = contract["body"]; a = b["assembly"]
    target = c23.wire_document(a["targetInstance"], wire); mapping_set = c23.wire_document(a["mappingSet"], wire)
    mapping = next(m for m in mapping_set["mappings"] if m["mappingId"] == a["mappingId"])
    sources = [c23.wire_document(p, wire) for p in a["sources"]]
    ops = []
    if a["shape"] == "graph":
        graphs = {(p["id"], p["version"]): c23.wire_document(p, wire) for p in a["graphs"]}
        v = mapping["valueRef"]; nodes, _, _ = c24.output_dependencies(graphs, (v["graphRef"]["id"], v["graphRef"]["version"]), v["nodeId"])
        ops = sorted(next(n for n in graphs[g]["nodes"] if n["nodeId"] == nid)["op"] for g, nid in nodes)
    ops += [f"cast:{t['to']}" for t in mapping["transform"]]
    key = {"semanticDefinition": _pin(a["semanticDefinition"]), "memberPath": a["memberPath"],
           "semanticContext": {k: b["semanticContextRef"][k] for k in ("id", "version", "digest")},
           "targetInstance": _pin(a["targetInstance"]), "equipment": target["equipmentInstanceId"]}
    shown = {"contract": {k: contract[k] for k in ("id", "version", "digest")}, "snapshotDigest": b["snapshotRef"]["digest"],
             "endpoint": b["endpoint"]["nodeKey"], "output": _output(b), "representation": result["representation"]["status"],
             "businessContextFit": result["businessContextFit"]}
    transform = {"inputStage": sorted(s["inputStage"] for s in sources), "ops": ops, "representation": result["representation"]["status"]}
    fit = result["staticFit"]["type"] == "match" and result["staticFit"]["unit"] == "match"
    return key, shown, transform, fit


def compare_27(a, result_a, b, result_b, wire):
    """The relation of two checked 2.7.0 contracts: not-comparable, different-output or candidate."""
    sa, sb = _side(a, result_a, wire), _side(b, result_b, wire)
    differs = [k for k in KEY if sa[0][k] != sb[0][k]]
    if differs: relation = "not-comparable"
    elif sa[3] and sb[3]: relation = "candidate"  # same member, so both outputs are then its type and unit
    else: relation = "different-output"
    confirmed = sum(s[1]["businessContextFit"] == "confirmed" for s in (sa, sb))
    return {"relation": relation, "differs": differs, "confirmation": ("none", "one", "both")[confirmed],
            "sides": sorted((sa[1], sb[1]), key=lambda s: s["contract"]["digest"]),
            "inputTransform": {"compared": "not-compared", "differences": [k for k in ("inputStage", "ops", "representation") if sa[2][k] != sb[2][k]]}}
