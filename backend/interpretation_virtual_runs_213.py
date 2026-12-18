"""Editor 2.13.0: a virtual run of one 2.11.0 or 2.12.0 generation contract on the existing preview engine (P4-F C2b-3).

As 2.10.0 (interpretation_virtual_runs_210), with more of the engine's report compared: the exact error codes of a
blocked case, the losses of a value, and the selection a selector made. Expected results come from an independent
oracle and are only compared here. A matching case is a test result, not a generation result. Nothing here changes a
contract's own check result, adopts or submits anything. Rules: fixtures/solution-intake/virtual-run-2.13.0.
"""
import copy

import interpretation_intake as ii
import interpretation_virtual_runs_210 as v210
import preview
from interpretation_intake import Violation

VERSION = "2.13.0"
KIND = "virtual-run"
RUN_VERSIONS = ("2.11.0", "2.12.0")
NOT_COVERED = ["inputs-outside-cases", "product-behaviour", "vendor-scale-text", "product-overflow", "product-out-of-range-index", "unselected-candidates"]
SELECTION_FIELDS = ("selector", "requestedIndex", "selectedIndex", "defaultUsed")


def actual(contract, wire, case, built=None):
    """The normalized engine result of one case (RULES.md section 1)."""
    st, set_id, m = built or v210.state(contract, wire)
    r = preview.run(copy.deepcopy(st), set_id, m["mappingId"], copy.deepcopy(case["samples"]), 1,
                    copy.deepcopy(case["evaluation"]) if "temporalPolicy" in m else None)
    codes = lambda severity: sorted({i["code"] for i in r["issues"] if i["severity"] == severity})
    selections = [{k: s[k] for k in SELECTION_FIELDS} for s in r.get("selections", [])]
    if r["result"] is not None:
        x = r["result"]
        return {"outcome": "value", "value": x["value"], "type": x["valueType"], "unit": x["unit"], "quality": r["quality"],
                "losses": codes("loss"), "warnings": codes("warning"), "selections": selections}
    return {"outcome": "blocked", "codes": codes("error"), "losses": codes("loss"), "warnings": codes("warning"), "selections": selections}


def verdict(expected, got):
    """match or mismatch (RULES.md section 2)."""
    if expected["outcome"] == "value":
        ok = (got["outcome"] == "value" and got["type"] == expected["type"] and got["unit"] == expected["unit"] and v210._same(got["value"], expected["value"])
              and got["losses"] == expected["losses"] and got["selections"] == expected["selections"])
    else:
        ok = got["outcome"] == "blocked" and got["codes"] == expected["codes"]
    return "match" if ok else "mismatch"


def summary(cases):
    s = v210.summary(cases)
    s["lossyOutcomes"] = sum(c["actual"]["outcome"] == "value" and bool(c["actual"]["losses"]) for c in cases)
    return s


def build(rid, contract, wire, cases, expected):
    """A virtual run document for the given cases; expected maps caseId to the oracle's expected result."""
    built = v210.state(contract, wire); rows = []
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
    built = v210.state(contract, wire)
    for c in b["cases"]:
        if actual(contract, wire, c, built) != c["actual"]: raise Violation("run.actual-mismatch", c["caseId"])
    for c in b["cases"]:
        if verdict(c["expected"], c["actual"]) != c["verdict"]: raise Violation("run.verdict-mismatch", c["caseId"])
    s = summary(b["cases"])
    if b["summary"] != s: raise Violation("run.summary-mismatch")
    if b["status"] != ("passed-in-scope" if s["mismatched"] == 0 else "failed"): raise Violation("run.status-mismatch")
    return {"ok": True, "contract": f'{b["contract"]["contractVersion"]}/{b["contract"]["id"]}', "status": b["status"], "cases": s["cases"],
            "matched": s["matched"], "valueOutcomes": s["valueOutcomes"], "blockedOutcomes": s["blockedOutcomes"], "lossyOutcomes": s["lossyOutcomes"]}
