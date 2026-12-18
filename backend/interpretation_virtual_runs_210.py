"""Editor 2.10.0: a virtual run of one generation contract (2.3.0, 2.4.0, 2.5.0 or 2.7.0) on the existing preview engine.

The engine is called as it is; expected results come from an independent oracle and are only compared here. A matching
case is a test result, not a generation result: a case the oracle expects to be blocked matches when the engine blocks it.
Nothing here changes a contract's own check result, adopts or submits anything. Rules: fixtures/solution-intake/virtual-run-2.10.0.
"""
import copy
from decimal import Decimal, InvalidOperation

import interpretation_intake as ii
import interpretation_contracts_23 as c23
import preview
from interpretation_intake import Violation

VERSION = "2.10.0"
KIND = "virtual-run"
RUN_VERSIONS = ("2.3.0", "2.4.0", "2.5.0", "2.7.0")
NOT_COVERED = ["inputs-outside-cases", "product-behaviour", "vendor-scale-text"]


def state(contract, wire):
    """The engine state, the mapping set id and the mapping of the contract's assembly; every pin is checked as for the contract."""
    a = contract["body"]["assembly"]; doc = lambda p: c23.wire_document(p, wire)
    if a["shape"] == "template-application":
        app = doc(a["application"]); kind = lambda k: [d for d in app["generated"] if d["kind"] == k]
        sources = [d for d in app["sourceSnapshots"] if d["kind"] == "source-definition"]
        st = {"sources": [{"definition": s} for s in sources], "graphs": kind("value-graph"), "semantics": kind("semantic-definition"),
              "targets": kind("target-instance"), "mappings": kind("mapping-set")}
    else:
        sources = [doc(a["sourceDefinition"])] if a["shape"] == "mapping" else [doc(p) for p in a["sources"]]
        graphs = [] if a["shape"] == "mapping" else [doc(p) for p in a["graphs"]]
        st = {"sources": [{"definition": s} for s in sources], "graphs": graphs, "semantics": [doc(a["semanticDefinition"])],
              "targets": [doc(a["targetInstance"])], "mappings": [doc(a["mappingSet"])]}
    sets = [m for m in st["mappings"] if any(x["mappingId"] == a["mappingId"] for x in m["mappings"])]
    if len(sets) != 1: raise Violation("wire.mapping-missing", a["mappingId"])
    return st, sets[0]["id"], next(x for x in sets[0]["mappings"] if x["mappingId"] == a["mappingId"])


def actual(contract, wire, case, built=None):
    """The normalized engine result of one case (RULES.md section 1)."""
    st, set_id, m = built or state(contract, wire)
    r = preview.run(copy.deepcopy(st), set_id, m["mappingId"], copy.deepcopy(case["samples"]), 1,
                    copy.deepcopy(case["evaluation"]) if "temporalPolicy" in m else None)
    if r["result"] is not None:
        x = r["result"]
        return {"outcome": "value", "value": x["value"], "type": x["valueType"], "unit": x["unit"], "quality": r["quality"]}
    return {"outcome": "blocked", "codes": sorted({i["code"] for i in r["issues"] if i["severity"] == "error"})}


def _num(v):
    """An exact decimal for a JSON integer or a decimal string; None for anything else (a Boolean is not a number)."""
    if type(v) is int: return Decimal(v)
    if isinstance(v, str):
        try: d = Decimal(v)
        except InvalidOperation: return None
        return d if d.is_finite() else None
    return None


def _same(a, b):
    x, y = _num(a), _num(b)
    if x is not None and y is not None: return x == y
    return type(a) is type(b) and a == b


def verdict(expected, got):
    """match or mismatch (RULES.md section 2)."""
    if expected["outcome"] == "value":
        ok = got["outcome"] == "value" and got["type"] == expected["type"] and got["unit"] == expected["unit"] and _same(got["value"], expected["value"])
    else:
        ok = got["outcome"] == "blocked" and ("code" not in expected or expected["code"] in got["codes"])
    return "match" if ok else "mismatch"


def summary(cases):
    m = sum(c["verdict"] == "match" for c in cases); v = sum(c["actual"]["outcome"] == "value" for c in cases)
    return {"cases": len(cases), "matched": m, "mismatched": len(cases) - m, "valueOutcomes": v, "blockedOutcomes": len(cases) - v}


def build(rid, contract, wire, cases, expected):
    """A virtual run document for the given cases; expected maps caseId to the oracle's expected result."""
    built = state(contract, wire); rows = []
    for c in cases:
        got = actual(contract, wire, c, built)
        rows.append({"caseId": c["caseId"], "evaluation": c["evaluation"], "samples": c["samples"], "expected": expected[c["caseId"]],
                     "actual": got, "verdict": verdict(expected[c["caseId"]], got)})
    s = summary(rows)
    doc = {"kind": KIND, "contractVersion": VERSION, "id": rid, "version": "1.0.0",
           "body": {"contract": {k: contract[k] for k in ("kind", "contractVersion", "id", "version", "digest")}, "engine": "preview",
                    "cases": rows, "summary": s, "status": "passed-in-scope" if s["mismatched"] == 0 else "failed", "notCovered": list(NOT_COVERED)}}
    doc["digest"] = ii.digest(doc); return doc


def check(doc, contract, wire):
    """The check of RULES.md section 4. Returns the summary of a run that passes; raises Violation otherwise."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") != KIND: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, KIND)
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", doc["id"])
    b = doc["body"]; keys = ("kind", "contractVersion", "id", "version", "digest")
    if not isinstance(contract, dict) or [contract.get(k) for k in keys] != [b["contract"][k] for k in keys] or ii.digest(contract) != contract["digest"]:
        raise Violation("run.contract-mismatch", b["contract"]["id"])
    ids = [c["caseId"] for c in b["cases"]]
    if len(set(ids)) != len(ids): raise Violation("run.case-duplicate")
    built = state(contract, wire)
    for c in b["cases"]:
        if actual(contract, wire, c, built) != c["actual"]: raise Violation("run.actual-mismatch", c["caseId"])
    for c in b["cases"]:
        if verdict(c["expected"], c["actual"]) != c["verdict"]: raise Violation("run.verdict-mismatch", c["caseId"])
    s = summary(b["cases"])
    if b["summary"] != s: raise Violation("run.summary-mismatch")
    if b["status"] != ("passed-in-scope" if s["mismatched"] == 0 else "failed"): raise Violation("run.status-mismatch")
    return {"ok": True, "contract": f'{b["contract"]["contractVersion"]}/{b["contract"]["id"]}', "status": b["status"], "cases": s["cases"],
            "matched": s["matched"], "valueOutcomes": s["valueOutcomes"], "blockedOutcomes": s["blockedOutcomes"]}
