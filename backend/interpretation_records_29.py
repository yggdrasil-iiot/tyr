"""Editor 2.9.0: a record context, checked and evaluated in Tyr's virtual preview only.

A context takes one record from a virtual result set by an explicit key, ties it to its equipment and work order through
scope requirements, and lists constants with declared roles (identity, calibration, business-rule). It is not a wire
document: nothing here adopts or submits it, and there is no database. No row is chosen implicitly, and a failing field,
binding or scope fact is never replaced by a default; the result is blocked. Rules: fixtures/solution-intake/record-context-2.9.0.
"""
from datetime import datetime
from decimal import Decimal

import interpretation_intake as ii
from interpretation_intake import Violation
from interpretation_conditions_28 import form_ok

VERSION = "2.9.0"
KIND = "record-context"
BOUND = ("identity", "calibration")


def _dup(xs): return len(set(xs)) != len(xs)


def check(doc):
    """The check of RULES.md section 2. Returns the summary of a context that passes; raises Violation otherwise."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") != KIND: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, KIND)
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", doc["id"])
    b = doc["body"]
    fields = {x["name"]: x for x in b["fields"]}; consts = {c["name"]: c for c in b["constants"]}
    if _dup([x["name"] for x in b["fields"]]): raise Violation("context.field-duplicate")
    if _dup([c["name"] for c in b["constants"]]): raise Violation("context.constant-duplicate")
    if _dup([r["id"] for r in b["scope"] if r["kind"] == "declared"]): raise Violation("context.scope-duplicate")
    equals = [r for r in b["scope"] if r["kind"] == "field-equals"]
    for n in b["keyFields"] + b["select"]["by"] + [r["field"] for r in equals]:
        if n not in fields: raise Violation("context.reference-unknown", n)
    for r in equals:
        if r["constant"] not in consts: raise Violation("context.reference-unknown", r["constant"])
    for n in b["select"]["by"]:
        if n not in b["keyFields"]: raise Violation("context.select-not-key", n)
    for n in b["keyFields"]:
        if fields[n]["nullable"] or fields[n]["type"] != "String": raise Violation("context.key-field", n)
    for c in b["constants"]:
        ends = [c["value"]] if c["role"] == "business-rule" else [c["range"]["min"], c["range"]["max"]] if c["role"] == "calibration" else []
        if not all(form_ok(c["type"], v) for v in ends): raise Violation("context.constant-type", c["name"])
        if c["role"] == "calibration" and _cmp(c["type"], c["range"]["min"]) > _cmp(c["type"], c["range"]["max"]):
            raise Violation("context.range-empty", c["name"])
    for r in equals:
        if consts[r["constant"]]["role"] != "identity": raise Violation("context.scope-role", r["constant"])
        if fields[r["field"]]["type"] != "String": raise Violation("context.scope-type", r["field"])
    return {"ok": True, "fields": sorted(fields), "keyFields": sorted(b["keyFields"]), "select": sorted(b["select"]["by"]),
            "constants": sorted(consts), "scope": len(b["scope"])}


def _cmp(t, v): return Decimal(v) if t == "Double" else v


# ---- evaluation (RULES.md section 3); the context must have passed check() ----

def _time(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _refused(b, case):
    consts = {c["name"]: c for c in b["constants"]}
    key = case["key"]
    if not isinstance(key, dict) or set(key) != set(b["select"]["by"]) or any(not isinstance(v, str) for v in key.values()):
        return "case.key-shape"
    for n in case["bindings"]:
        if n not in consts: return "case.binding-unknown"
        if consts[n]["role"] == "business-rule": return "case.binding-fixed"
    ids = {r["id"] for r in b["scope"] if r["kind"] == "declared"}
    if any(i not in ids for i in case["declarations"]): return "case.declaration-unknown"
    return None


def _input_reasons(b, case):
    out = []; res = case["result"]; at = _time(case["evaluatedAt"])
    if res["quality"] != "good": out.append("result-bad")
    age = (at - _time(res["capturedAt"])).total_seconds() * 1000
    if age < 0: out.append("result-future")
    elif age > b["time"]["maxAgeMs"]: out.append("result-stale")
    fields = {x["name"]: x for x in b["fields"]}; keys = b["keyFields"]; seen = set()
    for i, r in enumerate(res["rows"]):
        if not isinstance(r, dict): out.append(f"row-shape:{i}"); continue
        for n in r:
            if n not in fields: out.append(f"row-field-unknown:{i}:{n}")
        for n, fd in fields.items():
            if n not in r: out.append(f"row-field-missing:{i}:{n}"); continue
            v = r[n]
            if v is None:
                if not fd["nullable"]: out.append(f"row-null:{i}:{n}")
            elif not form_ok(fd["type"], v): out.append(f"row-type:{i}:{n}")
            elif n in keys and v == "": out.append(f"row-key-empty:{i}:{n}")
        if all(isinstance(r.get(k), str) and r.get(k) != "" for k in keys):
            full = tuple(r[k] for k in keys)
            if full in seen: out.append(f"key-duplicate:{i}")
            seen.add(full)
    for c in b["constants"]:
        if c["role"] not in BOUND: continue
        n = c["name"]
        if n not in case["bindings"]: out.append("binding-missing:" + n); continue
        v = case["bindings"][n]
        if not form_ok(c["type"], v): out.append("binding-type:" + n)
        elif c["role"] == "calibration" and not _cmp(c["type"], c["range"]["min"]) <= _cmp(c["type"], v) <= _cmp(c["type"], c["range"]["max"]):
            out.append("binding-range:" + n)
    return sorted(out)


def _blocked(stage, reasons): return {"status": "blocked", "stage": stage, "row": None, "record": None, "constants": None, "reasons": reasons}


def evaluate(doc, case):
    """One case against one checked context: the selected record, blocked with the reasons of one stage, or a refused case."""
    b = doc["body"]
    code = _refused(b, case)
    if code: return {"status": "refused", "code": code}
    reasons = _input_reasons(b, case)
    if reasons: return _blocked("input", reasons)
    rows = case["result"]["rows"]; key = case["key"]
    hits = [i for i, r in enumerate(rows) if all(r[k] == key[k] for k in b["select"]["by"])]
    if len(hits) != 1: return _blocked("select", ["select-none" if not hits else "select-many"])
    row = rows[hits[0]]; binds = case["bindings"]; decl = case["declarations"]; out = []
    for r in b["scope"]:
        if r["kind"] == "field-equals":
            if row[r["field"]] != binds[r["constant"]]: out.append("scope-mismatch:" + r["field"])
        else:
            s = decl.get(r["id"], "unknown")
            if s == "disputed": out.append("scope-disputed:" + r["id"])
            elif s != "confirmed": out.append("scope-unconfirmed:" + r["id"])
    if out: return _blocked("scope", sorted(out))
    consts = {c["name"]: {"role": c["role"], "value": c["value"] if c["role"] == "business-rule" else binds[c["name"]]} for c in b["constants"]}
    return {"status": "value", "row": hits[0], "record": row, "constants": consts, "reasons": []}
