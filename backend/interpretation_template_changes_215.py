"""Editor 2.15.0: template changes and object applications (P4-F C3b).

A template change classifies, member by member, what a new revision of a 2.14.0 object template changes against the one
in use, and what that requires; a meaning changed under the same URI is refused. An object application binds one pinned
template to one equipment; a new template revision never reaches it, and it never moves to another equipment. Editor
documents only: nothing adopts, submits or writes a lifecycle event. Rules: fixtures/solution-intake/template-change-2.15.0.
"""
import itertools
from decimal import Decimal

import interpretation_intake as ii
import interpretation_conditions_28 as c28
import interpretation_templates_214 as t214
from interpretation_intake import Violation

VERSION = "2.15.0"
PIN_KEYS = ("kind", "contractVersion", "id", "version", "digest")
MAX_TABLE_INPUTS = 8
REQUIRES = {"new-meaning": ["impact-review", "new-uri"], "meaning-change": ["impact-review", "new-uri"],
            "rule-change": ["new-template-pin", "virtual-test"], "address": ["new-application-pin", "virtual-test"], "unchanged": []}
TABLE_AT = "2026-01-01T00:00:00.000Z"


def _own(doc, kind):
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") != kind: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, kind)
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", doc["id"])


def _template(pin, parts, code):
    doc = parts.get((pin["kind"], pin["id"], pin["version"]))
    if not isinstance(doc, dict) or [doc.get(k) for k in PIN_KEYS] != [pin[k] for k in PIN_KEYS]: raise Violation(code, pin["id"])
    t214.check(doc, parts)
    return doc


def _version(v): return tuple(int(x) for x in v.split("."))


def table(rule, rename):
    """The rule's value for every combination of its inputs, inputs in renamed-name order; None when it has none."""
    inputs = rule["body"]["inputs"]
    if len(inputs) > MAX_TABLE_INPUTS or any(x["type"] != "Boolean" for x in inputs): return None
    names = sorted(inputs, key=lambda x: rename.get(x["name"], x["name"]))
    out = []
    for combo in itertools.product((False, True), repeat=len(names)):
        case = {"evaluatedAt": TABLE_AT, "inputs": {x["name"]: {"value": v, "quality": "good", "observedAt": TABLE_AT} for x, v in zip(names, combo)}}
        out.append(c28.evaluate(rule, case)["value"])
    return out


def _views(tpl, parts, rename):
    """Per member: (signature, uri, footprint, expression, names, table) of one template, names replaced by rename."""
    b = tpl["body"]; record, rules = t214._resolve(b, parts)
    slots = {s["name"]: s for s in b["slots"]}
    fields = {f["name"]: f for f in record["body"]["fields"]} if record else {}
    consts = {c["name"]: c for c in record["body"]["constants"]} if record else {}
    conds = {c["name"]: c for c in b["conditions"]}
    rn = lambda x: t214._rn(x, rename)
    rec_footprint = (sorted(rn(record["body"]["select"]["by"])), rn([{k: v for k, v in r.items() if k != "statement"} for r in record["body"]["scope"]])) if record else None
    out = {}
    for m, d in zip(b["members"], b["derive"]):
        f = d["from"]; tab = None
        if f == "constant":
            c = consts[d["constant"]]; foot = (c["role"], c["type"], c.get("value") if c["role"] == "business-rule" else None)
        elif f == "record-field":
            x = fields[d["field"]]; foot = (x["type"], x["nullable"])
        elif f == "difference":
            s = slots[d["minuend"]["slot"]]; foot = (s["type"], s["scope"], fields[d["subtrahend"]["field"]]["type"])
        else:
            rule = rules[d["condition"]]; tab = table(rule, rename)
            foot = (rule["body"]["output"]["type"], tab if tab is not None else rn(rule["body"]))
        reads_record = f != "condition"
        expr = {"derive": rn({k: v for k, v in d.items() if k != "member"}), "frame": b["frame"],
                "record": rn(record["body"]) if reads_record and record else None,
                "rule": rn(rules[d["condition"]]["body"]) if f == "condition" else None,
                "inputs": rn(conds[d["condition"]]["inputs"]) if f == "condition" else None,
                "slot": (rn(d["minuend"]["slot"]), slots[d["minuend"]["slot"]]["type"], slots[d["minuend"]["slot"]]["scope"]) if f == "difference" else None}
        names = {k: v for k, v in d.items() if k != "member"}
        if f == "condition": names = dict(names, inputs=conds[d["condition"]]["inputs"])
        out[m["name"]] = {"signature": (m["type"], m["unit"]), "uri": m["semanticId"],
                          "footprint": (f, foot, rec_footprint if reads_record else None), "expression": expr, "names": names, "table": tab, "from": f}
    return out


def classify(a, b, parts, rename):
    """The members entry of a change from template a to template b (RULES.md section 3)."""
    va, vb = _views(a, parts, rename), _views(b, parts, {})
    out = []
    for m in [x["name"] for x in a["body"]["members"]]:
        x, y = va[m], vb[m]
        if x["uri"] != y["uri"]: ch = "new-meaning"
        elif x["signature"] != y["signature"] or x["footprint"] != y["footprint"]: ch = "meaning-change"
        elif x["expression"] != y["expression"]: ch = "rule-change"
        elif x["names"] != y["names"]: ch = "address"
        else: ch = "unchanged"
        eq = None
        if x["from"] == "condition" and y["from"] == "condition":
            eq = ("table" if x["table"] == y["table"] else None) if x["table"] is not None and y["table"] is not None else "not-computed"
        out.append({"member": m, "change": ch, "requires": REQUIRES[ch], "equivalence": eq})
    return out


def check_change(doc, parts):
    """The check of RULES.md section 4."""
    _own(doc, "template-change")
    b = doc["body"]
    a = _template(b["from"], parts, "change.pin-mismatch"); z = _template(b["to"], parts, "change.pin-mismatch")
    if (a["id"], a["version"]) == (z["id"], z["version"]): raise Violation("change.same-template")
    if a["id"] != z["id"]: raise Violation("change.template-id-differs")
    names = [m["name"] for m in a["body"]["members"]]
    if names != [m["name"] for m in z["body"]["members"]]: raise Violation("change.members-differ")
    if sorted(b["declared"]) != sorted(names): raise Violation("change.declared-mismatch")
    computed = classify(a, z, parts, b["rename"])
    if b["members"] != computed: raise Violation("change.classification-mismatch")
    for e in computed:
        if e["change"] == "meaning-change": raise Violation("change.uri-overwrite", e["member"])
        if b["declared"][e["member"]] == "changed" and e["change"] in ("rule-change", "address", "unchanged"): raise Violation("change.uri-overwrite", e["member"])
    for e in computed:
        if b["declared"][e["member"]] == "kept" and e["change"] == "new-meaning": raise Violation("change.declared-mismatch", e["member"])
    return {"ok": True, "members": computed, "requires": sorted({r for e in computed for r in e["requires"]})}


def _record(tpl, parts): return t214._resolve(tpl["body"], parts)[0]


def check_application(doc, parts):
    """The check of RULES.md section 5."""
    _own(doc, "object-application")
    b = doc["body"]
    tpl = _template(b["template"], parts, "application.template-stale")
    record = _record(tpl, parts)
    bound = {c["name"]: c for c in record["body"]["constants"] if c["role"] in ("identity", "calibration")} if record else {}
    if set(b["bindings"]) != set(bound): raise Violation("application.binding-mismatch")
    for n, c in bound.items():
        v = b["bindings"][n]
        if not c28.form_ok(c["type"], v): raise Violation("application.binding-mismatch", n)
        if c["role"] == "calibration":
            num = Decimal if c["type"] == "Double" else (lambda x: x)
            if not num(c["range"]["min"]) <= num(v) <= num(c["range"]["max"]): raise Violation("application.binding-mismatch", n)
    by = record["body"]["select"]["by"] if record else []
    if set(b["key"]) != set(by) or any(not isinstance(v, str) or v == "" for v in b["key"].values()): raise Violation("application.key-mismatch")
    if set(b["addresses"]) != {s["name"] for s in tpl["body"]["slots"]}: raise Violation("application.address-mismatch")
    return {"ok": True, "template": tpl["id"], "equipment": b["equipment"]}


def evaluate_application(doc, parts, case):
    """The 2.14.0 evaluation of the pinned template, with the application's key and bindings."""
    b = doc["body"]; tpl = _template(b["template"], parts, "application.template-stale")
    return t214.evaluate(tpl, parts, {"evaluatedAt": case["evaluatedAt"], "slots": case["slots"], "meaning": case["meaning"],
                                      "record": {"result": case["result"], "key": b["key"], "bindings": b["bindings"], "declarations": case["declarations"]}})


def compare_applications(old, new, parts, change=None):
    """What a new revision of an application requires (RULES.md section 5)."""
    o, n = old["body"], new["body"]
    if old["id"] != new["id"] or _version(new["version"]) <= _version(old["version"]): raise Violation("application.revision-order")
    tpl = _template(o["template"], parts, "application.template-stale")
    record = _record(tpl, parts)
    ident = [c["name"] for c in record["body"]["constants"] if c["role"] == "identity"] if record else []
    if any(o["bindings"].get(k) != n["bindings"].get(k) for k in ident): raise Violation("application.identity-moved")
    req = set()
    if o["template"] != n["template"]:
        if change is None or change["body"]["from"] != o["template"] or change["body"]["to"] != n["template"]: raise Violation("application.change-missing")
        req |= set(check_change(change, parts)["requires"])
    if o["addresses"] != n["addresses"] or o["key"] != n["key"]: req |= set(REQUIRES["address"])
    return {"ok": True, "requires": sorted(req)}
