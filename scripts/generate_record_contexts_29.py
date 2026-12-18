"""Synthetic fixtures for editor 2.9.0 record contexts (P4-F stage C, C1b).

Written by Tyr: four valid contexts, refused variants with one violation each, and the check and evaluation cases.
No product file and no database. `--check` fails when a generated file is out of date. Expected results live in
oracle.json, written separately from the rules without reading the implementation.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend")]
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/record-context-2.9.0"
AT = "2026-12-18T00:00:01.000Z"
CAP = "2026-12-18T00:00:00.800Z"
STALE, EDGE, FUTURE = "2026-12-17T23:59:59.900Z", "2026-12-18T00:00:00.000Z", "2026-12-18T00:00:01.200Z"


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def f(name, t, nullable=False): return {"name": name, "type": t, "nullable": nullable}
def identity(name): return {"name": name, "role": "identity", "type": "String", "binding": "application"}
def rule_const(name, t, v): return {"name": name, "role": "business-rule", "type": t, "value": v, "binding": "fixed"}


def context(cid, fields, keys, by, constants, scope):
    return stamp({"kind": "record-context", "contractVersion": "2.9.0", "id": "syn-r29." + cid, "version": "1.0.0",
                  "body": {"fields": fields, "keyFields": keys, "select": {"by": by}, "constants": constants, "scope": scope,
                           "time": {"maxAgeMs": 1000}}})


VALID = {
    "work-order": context("work-order", [f("workOrderId", "String"), f("equipmentId", "String"), f("productCode", "String"), f("rejectedCount", "Int32")],
                          ["workOrderId"], ["workOrderId"],
                          [identity("equipmentIdentity"), rule_const("stopCode", "Int32", 0), rule_const("runCode", "Int32", 1), rule_const("faultCode", "Int32", 2)],
                          [{"kind": "field-equals", "field": "equipmentId", "constant": "equipmentIdentity"},
                           {"kind": "declared", "id": "counter-scope", "statement": "completedCount counts the selected work order"}]),
    "plant-orders": context("plant-orders", [f("plant", "String"), f("orderNo", "String"), f("quantity", "Int32")],
                            ["plant", "orderNo"], ["orderNo"], [], []),
    "calibrated": context("calibrated", [f("lineId", "String"), f("rawCount", "Int32"), f("note", "String", True)],
                          ["lineId"], ["lineId"],
                          [identity("lineIdentity"),
                           {"name": "scaleFactor", "role": "calibration", "type": "Double", "unit": "1", "range": {"min": "0.5", "max": "2.0"},
                            "revision": "CAL-2026-07", "binding": "application"}],
                          [{"kind": "field-equals", "field": "lineId", "constant": "lineIdentity"}]),
    "flags": context("flags", [f("tagId", "String"), f("enabled", "Boolean"), f("level", "Double", True)],
                     ["tagId"], ["tagId"], [rule_const("defaultMode", "String", "auto")], []),
}


def variant(base, change, restamp=True):
    d = copy.deepcopy(VALID[base]); change(d)
    return stamp(d) if restamp else d


def body(d): return d["body"]
def const_(d, n): return next(c for c in body(d)["constants"] if c["name"] == n)
def field(d, n): return next(x for x in body(d)["fields"] if x["name"] == n)


REFUSED = {
    "kind-unknown": lambda: variant("work-order", lambda d: d.__setitem__("kind", "condition-rule")),
    "version-unsupported": lambda: variant("work-order", lambda d: d.__setitem__("contractVersion", "2.8.0"), restamp=False),
    "non-integer-number": lambda: variant("work-order", lambda d: body(d)["time"].__setitem__("maxAgeMs", 1000.5), restamp=False),
    "digest-mismatch": lambda: variant("work-order", lambda d: const_(d, "faultCode").__setitem__("value", 3), restamp=False),
    "implicit-first-row": lambda: variant("work-order", lambda d: body(d)["select"].__setitem__("pick", "first")),
    "business-rule-bindable": lambda: variant("work-order", lambda d: const_(d, "runCode").__setitem__("binding", "application")),
    "identity-not-string": lambda: variant("work-order", lambda d: const_(d, "equipmentIdentity").__setitem__("type", "Int32")),
    "constant-observed-at": lambda: variant("work-order", lambda d: const_(d, "faultCode").__setitem__("observedAt", CAP)),
    "field-duplicate": lambda: variant("plant-orders", lambda d: body(d)["fields"].append(f("quantity", "Int32"))),
    "constant-duplicate": lambda: variant("work-order", lambda d: body(d)["constants"].append(rule_const("runCode", "Int32", 1))),
    "scope-duplicate": lambda: variant("work-order", lambda d: body(d)["scope"].append({"kind": "declared", "id": "counter-scope", "statement": "the same scope again"})),
    "reference-unknown": lambda: variant("plant-orders", lambda d: body(d).__setitem__("keyFields", ["plantId", "orderNo"])),
    "reference-unknown-constant": lambda: variant("work-order", lambda d: body(d)["scope"][0].__setitem__("constant", "equipmentIdent")),
    "select-not-key": lambda: variant("plant-orders", lambda d: body(d)["select"].__setitem__("by", ["quantity"])),
    "key-field-nullable": lambda: variant("plant-orders", lambda d: field(d, "plant").__setitem__("nullable", True)),
    "key-field-type": lambda: variant("work-order", lambda d: (body(d).__setitem__("keyFields", ["rejectedCount"]), body(d)["select"].__setitem__("by", ["rejectedCount"]))),
    "constant-type": lambda: variant("work-order", lambda d: const_(d, "faultCode").__setitem__("value", "2")),
    "range-type": lambda: variant("calibrated", lambda d: const_(d, "scaleFactor")["range"].__setitem__("max", 2)),
    "range-empty": lambda: variant("calibrated", lambda d: const_(d, "scaleFactor")["range"].update({"min": "2.0", "max": "0.5"})),
    "scope-role": lambda: variant("flags", lambda d: body(d)["scope"].append({"kind": "field-equals", "field": "tagId", "constant": "defaultMode"})),
    "scope-type": lambda: variant("work-order", lambda d: body(d)["scope"][0].__setitem__("field", "rejectedCount")),
}


def row(wo="WO-100", eq="EQ-01", product="PRODUCT-A", rejected=10): return {"workOrderId": wo, "equipmentId": eq, "productCode": product, "rejectedCount": rejected}
def rs(rows, cap=CAP, quality="good"): return {"capturedAt": cap, "quality": quality, "rows": rows}
OK = {"counter-scope": "confirmed"}


def ev(cid, ctx, result, key, bindings=None, declarations=None):
    return {"id": cid, "context": f"valid/{ctx}.json",
            "case": {"evaluatedAt": AT, "result": result, "key": key, "bindings": bindings or {}, "declarations": declarations or {}}}


def wo(cid, rows, key="WO-100", eq="EQ-01", declarations=OK, **kw):
    return ev(cid, "work-order", rs(rows, **kw), {"workOrderId": key}, {"equipmentIdentity": eq}, declarations)


def without(r, k): r = dict(r); r.pop(k); return r


EVALUATIONS = [
    wo("wo-normal", [row(), row("WO-101", product="PRODUCT-B", rejected=3)]),
    wo("wo-none", [row("WO-101")], key="WO-100"),
    wo("wo-empty-set", []),
    wo("wo-duplicate-key", [row(), row(rejected=11)]),
    wo("wo-null-required", [row(product=None)]),
    wo("wo-null-key", [row(), row(None)]),
    wo("wo-empty-key", [row(), row("")]),
    wo("wo-bad-other-row", [row(), row("WO-101", rejected="3")]),
    wo("wo-field-unknown", [dict(row(), shift="A")]),
    wo("wo-field-missing", [without(row(), "productCode")]),
    wo("wo-int32-overflow", [row(rejected=2147483648)]),
    wo("wo-row-shape", [row(), ["WO-101"]]),
    wo("wo-equipment-mismatch", [row(eq="EQ-02")]),
    wo("wo-scope-absent", [row()], declarations={}),
    wo("wo-scope-unknown", [row()], declarations={"counter-scope": "unknown"}),
    wo("wo-scope-disputed", [row()], declarations={"counter-scope": "disputed"}),
    wo("wo-mismatch-and-unconfirmed", [row(eq="EQ-02")], declarations={}),
    wo("wo-result-bad", [row()], quality="bad"),
    wo("wo-result-stale", [row()], cap=STALE),
    wo("wo-result-age-edge", [row()], cap=EDGE),
    wo("wo-result-future", [row()], cap=FUTURE),
    wo("wo-input-before-select", [row("WO-101", product=None)]),
    ev("wo-binding-missing", "work-order", rs([row()]), {"workOrderId": "WO-100"}, {}, OK),
    ev("wo-binding-type", "work-order", rs([row()]), {"workOrderId": "WO-100"}, {"equipmentIdentity": 1}, OK),
    ev("wo-binding-fixed", "work-order", rs([row()]), {"workOrderId": "WO-100"}, {"equipmentIdentity": "EQ-01", "runCode": 5}, OK),
    ev("wo-binding-unknown", "work-order", rs([row()]), {"workOrderId": "WO-100"}, {"equipmentIdentity": "EQ-01", "lineIdentity": "L1"}, OK),
    ev("wo-key-shape", "work-order", rs([row()]), {"workOrderId": "WO-100", "equipmentId": "EQ-01"}, {"equipmentIdentity": "EQ-01"}, OK),
    ev("wo-declaration-unknown", "work-order", rs([row()]), {"workOrderId": "WO-100"}, {"equipmentIdentity": "EQ-01"}, {"counter-scope": "confirmed", "shift-scope": "confirmed"}),
    ev("plant-many", "plant-orders", rs([{"plant": "P1", "orderNo": "100", "quantity": 5}, {"plant": "P2", "orderNo": "100", "quantity": 7}]), {"orderNo": "100"}),
    ev("plant-one", "plant-orders", rs([{"plant": "P1", "orderNo": "100", "quantity": 5}, {"plant": "P2", "orderNo": "200", "quantity": 7}]), {"orderNo": "100"}),
    ev("plant-duplicate-full-key", "plant-orders", rs([{"plant": "P1", "orderNo": "100", "quantity": 5}, {"plant": "P1", "orderNo": "100", "quantity": 6}]), {"orderNo": "100"}),
    ev("cal-normal", "calibrated", rs([{"lineId": "L1", "rawCount": 40, "note": None}]), {"lineId": "L1"}, {"lineIdentity": "L1", "scaleFactor": "1.25"}),
    ev("cal-edge", "calibrated", rs([{"lineId": "L1", "rawCount": 40, "note": "ok"}]), {"lineId": "L1"}, {"lineIdentity": "L1", "scaleFactor": "2.00"}),
    ev("cal-above", "calibrated", rs([{"lineId": "L1", "rawCount": 40, "note": None}]), {"lineId": "L1"}, {"lineIdentity": "L1", "scaleFactor": "2.01"}),
    ev("cal-number-form", "calibrated", rs([{"lineId": "L1", "rawCount": 40, "note": None}]), {"lineId": "L1"}, {"lineIdentity": "L1", "scaleFactor": 1}),
    ev("cal-two-reasons", "calibrated", rs([{"lineId": "L1", "rawCount": 40, "note": None}]), {"lineId": "L1"}, {"scaleFactor": "0.4"}),
    ev("cal-line-mismatch", "calibrated", rs([{"lineId": "L1", "rawCount": 40, "note": None}]), {"lineId": "L1"}, {"lineIdentity": "L2", "scaleFactor": "1.0"}),
    ev("flags-normal", "flags", rs([{"tagId": "T1", "enabled": True, "level": "12.50"}, {"tagId": "T2", "enabled": False, "level": None}]), {"tagId": "T2"}),
    ev("flags-boolean-form", "flags", rs([{"tagId": "T1", "enabled": 1, "level": "1.0"}]), {"tagId": "T1"}),
    ev("flags-key-not-string", "flags", rs([{"tagId": "T1", "enabled": True, "level": "1.0"}]), {"tagId": 1}),
]


def files():
    out = {"valid/" + k + ".json": dump(v) for k, v in VALID.items()}
    out.update({"refused/" + k + ".json": dump(fn()) for k, fn in REFUSED.items()})
    out["refused/not-an-object.json"] = dump([])
    checks = [{"id": p[:-5].replace("/", "-"), "document": p} for p in sorted(out)]
    out["cases.json"] = dump({"about": "Cases for editor 2.9.0 record contexts; expected results are in oracle.json.", "checks": checks, "evaluations": EVALUATIONS})
    return out


if __name__ == "__main__":
    check = "--check" in sys.argv; stale = []
    for rel, text in files().items():
        p = OUT/rel
        if check:
            if not p.is_file() or p.read_text(encoding="utf-8") != text: stale.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8", newline="\n")
    if stale: print("stale:", *stale); sys.exit(1)
