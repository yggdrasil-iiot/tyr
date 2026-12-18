"""Editor 2.14.0: an object template made of PLC slots, one record context and condition rules (P4-F C3a).

A Tyr-written template, tested on synthetic virtual inputs only: the record context (2.9.0) and the condition rules
(2.8.0) are evaluated as they are, and each member of the object is made from a constant, a record field, the exact
difference of a PLC slot and a record field, or a condition. Every fact names one of four sources. Nothing here is a
wire document, adopts or submits anything, or reads a database. Rules: fixtures/solution-intake/object-template-2.14.0.
"""
from datetime import datetime

import interpretation_intake as ii
import interpretation_conditions_28 as c28
import interpretation_records_29 as r29
from interpretation_intake import Violation

VERSION = "2.14.0"
KIND = "object-template"
SOURCES = ("mimir-fact", "reviewer-declaration", "synthetic", "product-unverified")
PIN_KEYS = ("kind", "contractVersion", "id", "version", "digest")
SLOT_FORM = {"Boolean": "Boolean", "UInt16": "Int32", "Int32": "Int32", "Double": "Double"}


def _time(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _part(pin, parts, kind, version, check):
    doc = parts.get((pin["kind"], pin["id"], pin["version"]))
    if (pin["kind"], pin["contractVersion"]) != (kind, version) or not isinstance(doc, dict) or [doc.get(k) for k in PIN_KEYS] != [pin[k] for k in PIN_KEYS]:
        raise Violation("template.pin-mismatch", pin["id"])
    check(doc)
    return doc


def _resolve(b, parts):
    record = _part(b["record"]["context"], parts, "record-context", "2.9.0", r29.check) if b["record"] else None
    rules = {c["name"]: _part(c["rule"], parts, "condition-rule", "2.8.0", c28.check) for c in b["conditions"]}
    return record, rules


def check(doc, parts):
    """The check of RULES.md section 3. parts maps (kind, id, version) to the pinned documents."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") != KIND: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, KIND)
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", doc["id"])
    b = doc["body"]
    record, rules = _resolve(b, parts)
    for xs in ([m["name"] for m in b["members"]], [m["semanticId"] for m in b["members"]], [s["name"] for s in b["slots"]],
               [c["name"] for c in b["conditions"]], [f["id"] for f in b["facts"]]):
        if len(set(xs)) != len(xs): raise Violation("template.name-duplicate")
    members = b["members"]; slots = {s["name"]: s for s in b["slots"]}
    if [d["member"] for d in b["derive"]] != [m["name"] for m in members]: raise Violation("template.derive-mismatch")
    fields = {f["name"]: f["type"] for f in record["body"]["fields"]} if record else {}
    consts = {c["name"]: c["type"] for c in record["body"]["constants"]} if record else {}
    conds = {c["name"]: c for c in b["conditions"]}
    for c in b["conditions"]:
        wanted = {x["name"]: x["type"] for x in rules[c["name"]]["body"]["inputs"]}
        if set(c["inputs"]) != set(wanted) or any(s not in slots for s in c["inputs"].values()): raise Violation("template.reference-unknown", c["name"])
    for d in b["derive"]:
        f = d["from"]
        if (f == "constant" and d["constant"] not in consts) or (f == "record-field" and d["field"] not in fields) or (f == "condition" and d["condition"] not in conds) \
                or (f == "difference" and (d["minuend"]["slot"] not in slots or d["subtrahend"]["field"] not in fields)):
            raise Violation("template.reference-unknown", d["member"])
    for m, d in zip(members, b["derive"]):
        f = d["from"]
        gives = {"constant": lambda: consts[d["constant"]], "record-field": lambda: fields[d["field"]], "difference": lambda: "Int32",
                 "condition": lambda: rules[d["condition"]]["body"]["output"]["type"]}[f]()
        if gives != m["type"]: raise Violation("template.type-mismatch", m["name"])
        if f == "difference" and (slots[d["minuend"]["slot"]]["type"] not in ("UInt16", "Int32") or fields[d["subtrahend"]["field"]] != "Int32"):
            raise Violation("template.type-mismatch", m["name"])
    for c in b["conditions"]:
        wanted = {x["name"]: x["type"] for x in rules[c["name"]]["body"]["inputs"]}
        if any(SLOT_FORM[slots[s]["type"]] != wanted[i] for i, s in c["inputs"].items()): raise Violation("template.type-mismatch", c["name"])
    for d in b["derive"]:
        if d["from"] == "difference" and slots[d["minuend"]["slot"]]["scope"] == "lifetime": raise Violation("template.stateful-unsupported", d["member"])
    if b["unsupported"]: raise Violation("template.stateful-unsupported", b["unsupported"][0]["feature"])
    return {"ok": True, "members": [m["name"] for m in members], "sources": {k: sum(f["source"] == k for f in b["facts"]) for k in SOURCES}}


def _slot_reason(name, slot, sample, at, max_age):
    if sample is None: return "slot-missing:" + name
    v = sample.get("value") if isinstance(sample, dict) else None
    if slot["type"] == "UInt16": ok = type(v) is int and 0 <= v <= 65535
    else: ok = c28.form_ok(slot["type"], v)
    if not ok: return "slot-type:" + name
    if sample.get("quality") != "good": return "slot-quality:" + name
    age = (at - _time(sample["observedAt"])).total_seconds() * 1000
    if age < 0: return "slot-future:" + name
    if age > max_age: return "slot-stale:" + name
    return None


def evaluate(doc, parts, case):
    """One case against one checked template (RULES.md section 4)."""
    b = doc["body"]; record, rules = _resolve(b, parts)
    slots = {s["name"]: s for s in b["slots"]}; at = _time(case["evaluatedAt"])
    if any(k not in slots for k in case["slots"]): return {"status": "refused", "code": "case.slot-unknown"}
    if any(k not in {m["name"] for m in b["members"]} for k in case["meaning"]): return {"status": "refused", "code": "case.member-unknown"}
    reasons = []; times = []; obj = {}
    rec = None
    if record:
        rec = r29.evaluate(record, dict(case["record"], evaluatedAt=case["evaluatedAt"]))
        if rec["status"] == "refused": return {"status": "refused", "code": rec["code"]}
        if rec["status"] == "blocked": reasons += ["record:" + r for r in rec["reasons"]]
        times.append(_time(case["record"]["result"]["capturedAt"]))
    max_age = record["body"]["time"]["maxAgeMs"] if record else 0
    read = set(); slot_bad = {}
    for d in b["derive"]:
        if d["from"] == "difference":
            s = d["minuend"]["slot"]; read.add(s)
            slot_bad[s] = _slot_reason(s, slots[s], case["slots"].get(s), at, max_age)
    reasons += [r for r in slot_bad.values() if r]
    inputs_ok = not reasons
    for d in b["derive"]:
        m = d["member"]; f = d["from"]
        if f in ("constant", "record-field"):
            if rec and rec["status"] == "value": obj[m] = rec["constants"][d["constant"]]["value"] if f == "constant" else rec["record"][d["field"]]
        elif f == "difference":
            s = d["minuend"]["slot"]
            if slot_bad[s] or rec["status"] != "value": continue
            minuend = case["slots"][s]["value"]; sub = rec["record"][d["subtrahend"]["field"]]
            if sub < 0 or sub > minuend: reasons.append("count-range:" + m); continue
            obj[m] = minuend - sub
        else:
            c = next(x for x in b["conditions"] if x["name"] == d["condition"])
            r = c28.evaluate(rules[c["name"]], {"evaluatedAt": case["evaluatedAt"], "inputs": {i: case["slots"][s] for i, s in c["inputs"].items() if s in case["slots"]}})
            used = {c["inputs"][i] for i in r["evaluated"]}; read |= used
            if r["status"] == "blocked": reasons += [f"condition:{c['name']}:{x}" for x in r["reasons"]]
            else: obj[m] = r["value"]
    for s in sorted(read):
        x = case["slots"].get(s)
        if isinstance(x, dict) and isinstance(x.get("observedAt"), str): times.append(_time(x["observedAt"]))
    if inputs_ok and len(times) >= 2 and (max(times) - min(times)).total_seconds() * 1000 > b["frame"]["maxSkewMs"]: reasons.append("frame-skew-exceeded")
    for m in b["members"]:
        s = case["meaning"].get(m["name"], "unknown")
        if s == "disputed": reasons.append("meaning-disputed:" + m["name"])
        elif s != "confirmed": reasons.append("meaning-unconfirmed:" + m["name"])
    if reasons: return {"status": "blocked", "object": None, "reasons": sorted(set(reasons))}
    return {"status": "value", "object": {m["name"]: obj[m["name"]] for m in b["members"]}, "reasons": []}


FREE_TEXT = {"statement", "role", "meaning", "basis", "reason"}


def _rn(x, rename):
    """x with every string that rename names replaced, and free text dropped."""
    if isinstance(x, str): return rename.get(x, x)
    if isinstance(x, list): return [_rn(v, rename) for v in x]
    if isinstance(x, dict): return {_rn(k, rename): _rn(v, rename) for k, v in x.items() if k not in FREE_TEXT}
    return x


def _definition(b, parts, rename):
    """The template's definition with names replaced by rename (RULES.md section 5); slot scopes apart."""
    record, rules = _resolve(b, parts)
    slots = sorted((rename.get(s["name"], s["name"]), s["type"]) for s in b["slots"])
    conds = sorted((rename.get(c["name"], c["name"]), _rn(rules[c["name"]]["body"], rename), _rn(c["inputs"], rename)) for c in b["conditions"])
    derive = [{k: (v if k == "member" else _rn(v, rename)) for k, v in d.items()} for d in b["derive"]]
    return {"derive": derive, "slots": slots, "conditions": conds, "record": _rn(record["body"], rename) if record else None,
            "frame": b["frame"]}


def same_definition(a, b, parts, rename):
    """same, different-meaning or different for two checked templates; rename maps names used by a to those used by b."""
    ma = [(m["name"], m["type"], m["unit"]) for m in a["body"]["members"]]; mb = [(m["name"], m["type"], m["unit"]) for m in b["body"]["members"]]
    if ma != mb or _definition(a["body"], parts, rename) != _definition(b["body"], parts, {}): return "different"
    scopes = lambda t, r: sorted((r.get(s["name"], s["name"]), s["scope"]) for s in t["body"]["slots"])
    if scopes(a, rename) != scopes(b, {}) or [m["semanticId"] for m in a["body"]["members"]] != [m["semanticId"] for m in b["body"]["members"]]:
        return "different-meaning"
    return "same"
