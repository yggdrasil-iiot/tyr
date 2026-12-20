"""Editor 2.16.0: conversion plans (P4-F C4a).

A dry run for one subject (a generation contract or an object template): six separate axes, a status (candidate or
blocked) and the blockers left. The subject's own check is run as merged and never changed; the only blocker a plan may
clear is virtual-equivalence-not-run, with a virtual run that passed. A stored plan is checked again against the current
documents and refused when stale. Nothing adopts or submits anything. Rules: fixtures/solution-intake/conversion-plan-2.16.0.
"""
import hashlib

import interpretation_intake as ii
import interpretation_contracts_23 as c23, interpretation_contracts_24 as c24, interpretation_contracts_25 as c25
import interpretation_contracts_26 as c26, interpretation_contracts_27 as c27, interpretation_contracts_211 as c211
import interpretation_contracts_212 as c212, interpretation_templates_214 as t214
import interpretation_conditions_28 as c28, interpretation_records_29 as r29
import interpretation_virtual_runs_210 as v210, interpretation_virtual_runs_213 as v213
from interpretation_intake import Violation

VERSION = "2.16.0"
KIND = "conversion-plan"
PIN_KEYS = ("kind", "contractVersion", "id", "version", "digest")
CHECKERS = {"2.3.0": c23.check_generation_contract_23, "2.4.0": c24.check_generation_contract_24, "2.5.0": c25.check_generation_contract_25,
            "2.6.0": c26.check_generation_contract_26, "2.7.0": c27.check_generation_contract_27,
            "2.11.0": c211.check_generation_contract_211, "2.12.0": c212.check_generation_contract_212}
RUNS = {"2.10.0": v210.check, "2.13.0": v213.check}
EARLIER = ("2.3.0", "2.4.0", "2.5.0", "2.6.0", "2.7.0")  # before the 2.11.0 value-flow rule
AXIS_OF = {"closure": "dependencies",
           "contained": "structure", "node-not-represented": "structure", "stateful": "structure", "state-unknown": "structure",
           "business-fit": "meaning", "virtual-equivalence-not-run": "virtualTest"}
AXES = ("dependencies", "structure", "representability", "virtualTest", "meaning", "approval")
NOT_RUN = "virtual-equivalence-not-run"


def pin(d): return {k: d[k] for k in PIN_KEYS}


def _sha(v): return hashlib.sha256(ii.jcs(v).encode("utf-8")).hexdigest()


def subject_result(subject, given):
    """The subject's own check result, as merged. given: the inputs of a contract's check (an optional "chain" holds the
    context's earlier contexts, newest first; it is fixed by the context's digest and not part of the workspace), or the
    parts of a template."""
    if subject.get("kind") == t214.KIND: return t214.check(subject, given["parts"])
    checker = CHECKERS.get(subject.get("contractVersion"))
    if subject.get("kind") != "generation-contract" or checker is None: raise Violation("plan.subject-unsupported")
    i = given["inputs"]
    return checker(subject, i["snapshot"], i["bundle"], i["profile"], i["decisions"], i["context"], given["wire"], tuple(i.get("chain", ())))


def workspace(subject, given, run):
    """The workspace SHA-256 of RULES.md section 4."""
    rows = [[d["kind"], d["id"], d["version"], d["digest"]] for d in [subject] + ([run] if run else [])]
    if subject["kind"] == t214.KIND:
        rows += [[d["kind"], d["id"], d["version"], d["digest"]] for d in given["parts"].values()]
    else:
        i = given["inputs"]
        docs = [i["snapshot"], i["bundle"], i["profile"], i["context"]] + list(i["decisions"])
        rows += [[d["kind"], d["id"], d["version"], d["digest"]] for d in docs]
        rows += [[k[0], k[1], k[2], hashlib.sha256(v).hexdigest()] for k, v in given["wire"].items()]
    return _sha(sorted(rows))


def _virtual(subject, run, given):
    if run is None: return "not-run", [NOT_RUN]
    if subject["kind"] == t214.KIND: raise Violation("plan.run-mismatch")
    check = RUNS.get(run.get("contractVersion")) if isinstance(run, dict) else None
    if check is None or run["body"].get("contract") != pin(subject): raise Violation("plan.run-mismatch")
    try: check(run, subject, given["wire"])
    except Violation: raise Violation("plan.run-mismatch")
    return ("passed-in-scope", []) if run["body"]["status"] == "passed-in-scope" else ("failed", ["virtual-test-failed"])


def split(blockers):
    """The reasons of each axis for a generation contract's blockers (RULES.md section 2); virtual-equivalence-not-run is
    left to the virtual test axis, and a blocker of no known prefix goes to representability, never dropped."""
    reasons = {a: [] for a in AXES}
    for x in blockers:
        if x != NOT_RUN: reasons[AXIS_OF.get(x.split(":")[0], "representability")].append(x)
    return {a: sorted(r) for a, r in reasons.items()}


def earlier_flow(subject, wire):
    """The value-flow rule of 2.11.0 step 8 on a contract of an earlier version (2.11.0 RULES.md section 4): the blocker
    `value-flow:<graph id>:<node id>:<engine code>` at the first node the engine would refuse, or none. The earlier
    result itself is kept; a refused flow blocks the conversion, never the plan."""
    a = subject["body"]["assembly"]
    if subject["contractVersion"] not in EARLIER or not a.get("graphs"): return []
    graphs = {c24._key(x): c23.wire_document(x, wire) for x in a["graphs"]}; sources = {c24._key(x): c23.wire_document(x, wire) for x in a["sources"]}
    m = next(x for x in c23.wire_document(a["mappingSet"], wire)["mappings"] if x["mappingId"] == a["mappingId"])
    try: c211.value_flow(graphs, sources, c24._key(m["valueRef"]["graphRef"]), m["valueRef"]["nodeId"])
    except Violation as e: return ["value-flow:" + str(e).split(" at ", 1)[1]]
    return []


def compute(subject, given, run):
    """The plan body of RULES.md sections 2 to 4 (without id and version)."""
    result = subject_result(subject, given)
    reasons = {a: [] for a in AXES}
    if subject["kind"] == t214.KIND:  # editor-only kinds (C1a): kind names come from their own modules
        b = subject["body"]
        reasons["representability"] = [f"editor-only:{k}" for k, used in ((t214.KIND, True), (r29.KIND, b["record"]), (c28.KIND, b["conditions"])) if used]
        reasons["meaning"] = ["business-fit:unknown"]
        target = None
    else:
        reasons = split(result["blockers"])
        reasons["representability"] = sorted(reasons["representability"] + earlier_flow(subject, given["wire"]))
        target = subject["body"]["assembly"]
    vt, vt_reasons = _virtual(subject, run, given)
    reasons["virtualTest"] = vt_reasons
    fit = [x.split(":", 1)[1] for x in reasons["meaning"] if x.startswith("business-fit:")]
    status = {"dependencies": "incomplete" if reasons["dependencies"] else "complete", "structure": "blocked" if reasons["structure"] else "interpreted",
              "representability": "blocked" if reasons["representability"] else "representable", "virtualTest": vt,
              "meaning": fit[0] if fit else "confirmed", "approval": "not-requested"}
    axes = {a: {"status": status[a], "reasons": sorted(reasons[a])} for a in AXES}
    blockers = sorted(x for a in AXES for x in reasons[a])
    plan_status = "blocked" if blockers else "candidate"
    return {"subject": pin(subject), "run": pin(run) if run else None,
            "basis": {"resultDigest": _sha(result), "workspace": workspace(subject, given, run) if plan_status == "candidate" else None},
            "target": target, "axes": axes, "status": plan_status, "blockers": blockers}


def build(pid, subject, given, run=None):
    doc = {"kind": KIND, "contractVersion": VERSION, "id": pid, "version": "1.0.0", "body": compute(subject, given, run)}
    doc["digest"] = ii.digest(doc); return doc


def check(doc, subject, given, run=None):
    """The check of RULES.md section 5, against the current documents."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") != KIND: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, KIND)
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", doc["id"])
    b = doc["body"]
    if not isinstance(subject, dict) or [subject.get(k) for k in PIN_KEYS] != [b["subject"][k] for k in PIN_KEYS]: raise Violation("plan.stale", "subject")
    if (b["run"] is None) != (run is None) or (run is not None and [run.get(k) for k in PIN_KEYS] != [b["run"][k] for k in PIN_KEYS]):
        raise Violation("plan.stale", "run")
    now = compute(subject, given, run)
    if b["basis"] != now["basis"]: raise Violation("plan.stale", "basis")
    if b["target"] != now["target"]: raise Violation("plan.target-mismatch")
    if (b["axes"], b["blockers"], b["status"]) != (now["axes"], now["blockers"], now["status"]): raise Violation("plan.mismatch")
    return {"ok": True, "status": now["status"], "blockers": now["blockers"], "axes": {a: now["axes"][a]["status"] for a in AXES}}
