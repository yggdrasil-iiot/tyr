"""Synthetic fixtures for editor 2.14.0 object templates (P4-F stage C, C3a).

Written by Tyr: the MES production-context template of docs/CANONICAL-SEMANTICS-AND-GENERATION.md section 5 on the
2.9.0 work-order record context and the 2.8.0 op-state-lazy rule, the same object written with another product's names,
refused variants with one violation each, the evaluation cases and the comparisons. No product file and no database.
`--check` fails when a generated file is out of date. Expected results live in oracle.json, written separately.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend")]
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/object-template-2.14.0"
SRC = R/"fixtures/solution-intake"
AT = "2026-12-18T00:00:01.000Z"
T = "2026-12-18T00:00:00.800Z"


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def load(p): return json.loads((SRC/p).read_text(encoding="utf-8"))
def pin(d): return {k: d[k] for k in ("kind", "contractVersion", "id", "version", "digest")}


WORK_ORDER = load("record-context-2.9.0/valid/work-order.json")
OP_STATE = load("condition-rule-2.8.0/valid/op-state-lazy.json")


def renamed(doc, new_id, names):
    """doc with every string equal to a key of names replaced, as another product would name it."""
    def rn(x):
        if isinstance(x, str): return names.get(x, x)
        if isinstance(x, list): return [rn(v) for v in x]
        if isinstance(x, dict): return {rn(k): rn(v) for k, v in x.items()}
        return x
    d = copy.deepcopy(doc); d["body"] = rn(d["body"]); d["id"] = new_id
    return stamp(d)


B_NAMES = {"workOrderId": "orderNo", "equipmentId": "machineId", "productCode": "partNo", "rejectedCount": "scrapQty",
           "equipmentIdentity": "machineIdentity", "alarmActive": "alarmBit", "running": "runBit",
           "in-alarm": "n-alarm", "in-running": "n-run", "c-fault": "k-fault", "c-run": "k-run", "c-stop": "k-stop"}
ORDERS_B = renamed(WORK_ORDER, "syn-t214.orders-b", B_NAMES)
STATE_B = renamed(OP_STATE, "syn-t214.state-b", B_NAMES)
STATE_SWAPPED = copy.deepcopy(STATE_B); STATE_SWAPPED["id"] = "syn-t214.state-swapped"
STATE_SWAPPED["body"]["branches"] = list(reversed(STATE_SWAPPED["body"]["branches"])); stamp(STATE_SWAPPED)
PART_BROKEN = copy.deepcopy(WORK_ORDER); PART_BROKEN["id"] = "syn-t214.orders-broken"; stamp(PART_BROKEN)
PART_BROKEN["body"]["time"]["maxAgeMs"] = 2000  # changed after the digest: its own check fails
PARTS = {"orders-a": WORK_ORDER, "state-a": OP_STATE, "orders-b": ORDERS_B, "state-b": STATE_B, "state-swapped": STATE_SWAPPED,
         "orders-broken": PART_BROKEN}

MEMBERS = [("equipmentId", "String", "none", "equipment identifier", "the stable business identifier of the equipment this object stands for"),
           ("workOrderId", "String", "none", "work order", "the work order explicitly selected for this context"),
           ("productCode", "String", "none", "product code", "the product code of the same work order"),
           ("goodCount", "Int32", "1", "good count", "completed minus rejected of the same work order; not a rate and not a lifetime total"),
           ("operationState", "Int32", "1", "operation state", "0 STOP, 1 RUN, 2 FAULT; an active alarm wins over the run bit")]


def facts(n):
    return [{"id": "f-equipment", "statement": f"{n['equipmentIdentity']} is bound per application to the equipment identifier", "source": "reviewer-declaration"},
            {"id": "f-counter", "statement": f"{n['completedCount']} counts the selected work order", "source": "reviewer-declaration"},
            {"id": "f-db", "statement": "the work-order result set and its rows are virtual inputs written by Tyr", "source": "synthetic"},
            {"id": "f-plc", "statement": "the PLC slot values are virtual inputs written by Tyr", "source": "synthetic"},
            {"id": "f-tags", "statement": "the alarm and run tags exist in the PLC program as Boolean tags", "source": "mimir-fact"},
            {"id": "f-eval", "statement": "how the product evaluates the alarm and run conditions is not known", "source": "product-unverified"}]


def template(tid, n, orders, state, scope="work-order", unsupported=(), semantic="urn:example:mes:"):
    body = {"object": {"name": "equipmentProductionContext", "basis": "the production context of the equipment and work order named at evaluation"},
            "members": [{"name": m, "type": t, "unit": u, "semanticId": semantic + m, "meaning": mean} for m, t, u, _, mean in MEMBERS],
            "slots": [{"name": n["completedCount"], "type": "UInt16", "role": "completed count of the work order", "scope": scope},
                      {"name": n["running"], "type": "Boolean", "role": "run bit", "scope": "instant"},
                      {"name": n["alarmActive"], "type": "Boolean", "role": "alarm bit", "scope": "instant"}],
            "record": {"context": pin(orders)},
            "conditions": [{"name": n["opState"], "rule": pin(state), "inputs": {n["alarmActive"]: n["alarmActive"], n["running"]: n["running"]}}],
            "derive": [{"member": "equipmentId", "from": "constant", "constant": n["equipmentIdentity"]},
                       {"member": "workOrderId", "from": "record-field", "field": n["workOrderId"]},
                       {"member": "productCode", "from": "record-field", "field": n["productCode"]},
                       {"member": "goodCount", "from": "difference", "minuend": {"slot": n["completedCount"]}, "subtrahend": {"field": n["rejectedCount"]},
                        "cast": "Int32", "rounding": "exact"},
                       {"member": "operationState", "from": "condition", "condition": n["opState"]}],
            "frame": {"maxSkewMs": 500}, "facts": facts(n), "unsupported": list(unsupported)}
    return stamp({"kind": "object-template", "contractVersion": "2.14.0", "id": "syn-t214." + tid, "version": "1.0.0", "body": body})


A = {k: k for k in ("equipmentIdentity", "workOrderId", "productCode", "rejectedCount", "completedCount", "running", "alarmActive")} | {"opState": "opState"}
B = {"equipmentIdentity": "machineIdentity", "workOrderId": "orderNo", "productCode": "partNo", "rejectedCount": "scrapQty",
     "completedCount": "doneQty", "running": "runBit", "alarmActive": "alarmBit", "opState": "state"}
VALID = {"mes-a": template("mes-a", A, WORK_ORDER, OP_STATE),
         "mes-b": template("mes-b", B, ORDERS_B, STATE_B)}
OTHERS = {"mes-b-scope-unknown": template("mes-b-scope-unknown", B, ORDERS_B, STATE_B, scope="unknown"),
          "mes-b-run-first": template("mes-b-run-first", B, ORDERS_B, STATE_SWAPPED),
          "mes-b-other-uri": template("mes-b-other-uri", B, ORDERS_B, STATE_B, semantic="urn:example:other:")}


def variant(change, restamp=True):
    d = copy.deepcopy(VALID["mes-a"]); change(d["body"])
    return stamp(d) if restamp else d


def setitem(o, k, v): o[k] = v


def slot(b, n): return next(s for s in b["slots"] if s["name"] == n)


def der(b, m): return next(d for d in b["derive"] if d["member"] == m)


REFUSED = {
    "not-an-object": ["a list, not a template"],
    "kind-unknown": variant(lambda b: None) | {"kind": "object-blueprint"},
    "version-unsupported": variant(lambda b: None) | {"contractVersion": "2.13.0"},
    "non-integer-number": variant(lambda b: setitem(b["frame"], "maxSkewMs", 500.5), restamp=False),
    "schema-source-unknown": variant(lambda b: setitem(b["facts"][0], "source", "operator-memory")),
    "digest-mismatch": variant(lambda b: setitem(b["frame"], "maxSkewMs", 400), restamp=False),
    "pin-digest": variant(lambda b: setitem(b["record"]["context"], "digest", "0" * 64)),
    "pin-missing": variant(lambda b: setitem(b["conditions"][0]["rule"], "id", "syn-c28.op-state-absent")),
    "part-invalid": variant(lambda b: setitem(b["record"], "context", pin(PART_BROKEN))),
    "slot-duplicate": variant(lambda b: setitem(slot(b, "running"), "name", "alarmActive")),
    "semantic-duplicate": variant(lambda b: setitem(b["members"][2], "semanticId", "urn:example:mes:workOrderId")),
    "derive-order": variant(lambda b: setitem(b, "derive", [b["derive"][1], b["derive"][0]] + b["derive"][2:])),
    "field-unknown": variant(lambda b: setitem(der(b, "productCode"), "field", "productName")),
    "rule-input-unmapped": variant(lambda b: b["conditions"][0]["inputs"].pop("running")),
    "member-type": variant(lambda b: setitem(b["members"][3], "type", "Double")),
    "minuend-type": variant(lambda b: setitem(slot(b, "completedCount"), "type", "Double")),
    "condition-input-type": variant(lambda b: setitem(slot(b, "running"), "type", "Int32")),
    "lifetime-counter": variant(lambda b: setitem(slot(b, "completedCount"), "scope", "lifetime")),
    "declared-unsupported": variant(lambda b: setitem(b, "unsupported", [{"feature": "counter-baseline", "reason": "the product gives only a lifetime counter and a start-of-order baseline"}])),
}


def s(v, at=T, q="good"): return {"value": v, "quality": q, "observedAt": at}
ROWS = [{"workOrderId": "WO-100", "equipmentId": "EQ-01", "productCode": "PRODUCT-A", "rejectedCount": 10},
        {"workOrderId": "WO-101", "equipmentId": "EQ-01", "productCode": "PRODUCT-B", "rejectedCount": 3}]
ALL = {"equipmentId": "confirmed", "workOrderId": "confirmed", "productCode": "confirmed", "goodCount": "confirmed", "operationState": "confirmed"}


def case(cid, slots=None, rows=None, key="WO-100", eq="EQ-01", decl="confirmed", meaning=None, captured=T, bindings=None, template="mes-a"):
    sl = {"completedCount": s(1000), "running": s(True), "alarmActive": s(False)} if slots is None else slots
    return {"id": cid, "template": template, "case": {"evaluatedAt": AT, "slots": sl,
            "record": {"result": {"capturedAt": captured, "quality": "good", "rows": copy.deepcopy(ROWS) if rows is None else rows},
                       "key": {"workOrderId": key}, "bindings": {"equipmentIdentity": eq} if bindings is None else bindings,
                       "declarations": {} if decl is None else {"counter-scope": decl}},
            "meaning": ALL if meaning is None else meaning}}


def with_(base, **kw): return {"completedCount": s(1000), "running": s(True), "alarmActive": s(False)} | kw


EVALUATIONS = [
    case("normal"),
    case("alarm-wins", with_(None, alarmActive=s(True))),
    case("stopped", with_(None, running=s(False))),
    case("alarm-missing", {"completedCount": s(1000), "running": s(True)}),
    case("alarm-bad", with_(None, alarmActive=s(False, q="bad"))),
    case("alarm-wins-run-bad", with_(None, alarmActive=s(True), running=s(True, q="bad"))),
    case("run-bad", with_(None, running=s(True, q="bad"))),
    case("order-none", key="WO-999"),
    case("order-duplicate", rows=copy.deepcopy(ROWS) + [dict(ROWS[0], productCode="PRODUCT-Z")]),
    case("order-null-field", rows=[dict(ROWS[0], productCode=None), ROWS[1]]),
    case("other-equipment", eq="EQ-02"),
    case("counter-scope-unknown", decl=None),
    case("counter-scope-disputed", decl="disputed"),
    case("rejected-above-completed", with_(None, completedCount=s(9))),
    case("rejected-negative", rows=[dict(ROWS[0], rejectedCount=-1), ROWS[1]]),
    case("completed-zero-rejected-zero", with_(None, completedCount=s(0)), rows=[dict(ROWS[0], rejectedCount=0), ROWS[1]]),
    case("completed-max", with_(None, completedCount=s(65535))),
    case("completed-above-uint16", with_(None, completedCount=s(65536))),
    case("completed-stale", with_(None, completedCount=s(1000, at="2026-12-17T23:59:59.900Z"))),
    case("completed-bad-quality", with_(None, completedCount=s(1000, q="uncertain"))),
    case("completed-at-age-limit", {"completedCount": s(1000, at="2026-12-18T00:00:00.000Z"), "running": s(True, at="2026-12-18T00:00:00.400Z"),
                                    "alarmActive": s(False, at="2026-12-18T00:00:00.400Z")}, captured="2026-12-18T00:00:00.400Z"),
    case("record-frame-skew", captured="2026-12-18T00:00:00.200Z"),
    case("completed-future", with_(None, completedCount=s(1000, at="2026-12-18T00:00:01.200Z"))),
    case("record-stale", captured="2026-12-17T23:59:59.900Z"),
    case("frame-skew", {"completedCount": s(1000, at="2026-12-18T00:00:00.200Z"), "running": s(True), "alarmActive": s(False)}),
    case("frame-skew-unread-slot", {"completedCount": s(1000), "running": s(True, at="2026-12-18T00:00:00.100Z"), "alarmActive": s(True)}),
    case("frame-skew-read-slot", {"completedCount": s(1000), "running": s(True, at="2026-12-18T00:00:00.100Z"), "alarmActive": s(False)}),
    case("frame-edge", {"completedCount": s(1000, at="2026-12-18T00:00:00.300Z"), "running": s(True), "alarmActive": s(False)}),
    case("meaning-disputed", meaning=ALL | {"goodCount": "disputed"}),
    case("meaning-left-out", meaning={k: v for k, v in ALL.items() if k != "productCode"}),
    case("several-failures", {"running": s(True), "alarmActive": s(False, q="bad")}, eq="EQ-02"),
    case("slot-unknown", with_(None, speed=s(3))),
    case("member-unknown", meaning=ALL | {"cycleTime": "confirmed"}),
    case("binding-fixed", bindings={"equipmentIdentity": "EQ-01", "runCode": 1}),
    {"id": "other-product-normal", "template": "mes-b", "case": {"evaluatedAt": AT,
        "slots": {"doneQty": s(1000), "runBit": s(True), "alarmBit": s(False)},
        "record": {"result": {"capturedAt": T, "quality": "good", "rows": [{"orderNo": "WO-100", "machineId": "EQ-01", "partNo": "PRODUCT-A", "scrapQty": 10}]},
                   "key": {"orderNo": "WO-100"}, "bindings": {"machineIdentity": "EQ-01"}, "declarations": {"counter-scope": "confirmed"}},
        "meaning": ALL}},
]

RENAME = {"equipmentIdentity": "machineIdentity", "workOrderId": "orderNo", "productCode": "partNo", "rejectedCount": "scrapQty",
          "completedCount": "doneQty", "running": "runBit", "alarmActive": "alarmBit", "opState": "state", "equipmentId": "machineId",
          "in-alarm": "n-alarm", "in-running": "n-run", "c-fault": "k-fault", "c-run": "k-run", "c-stop": "k-stop"}
COMPARISONS = [
    {"id": "other-product", "a": "valid/mes-a.json", "b": "valid/mes-b.json", "rename": RENAME},
    {"id": "counter-scope-unknown", "a": "valid/mes-a.json", "b": "others/mes-b-scope-unknown.json", "rename": RENAME},
    {"id": "run-before-alarm", "a": "valid/mes-a.json", "b": "others/mes-b-run-first.json", "rename": RENAME},
    {"id": "other-semantic-ids", "a": "valid/mes-a.json", "b": "others/mes-b-other-uri.json", "rename": RENAME},
    {"id": "no-rename", "a": "valid/mes-a.json", "b": "valid/mes-b.json", "rename": {}},
    {"id": "itself", "a": "valid/mes-a.json", "b": "valid/mes-a.json", "rename": {}},
]


def files():
    out = {}
    for n, d in PARTS.items(): out[f"parts/{n}.json"] = dump(d)
    for n, d in VALID.items(): out[f"valid/{n}.json"] = dump(d)
    for n, d in OTHERS.items(): out[f"others/{n}.json"] = dump(d)
    for n, d in REFUSED.items(): out[f"refused/{n}.json"] = dump(d)
    out["cases.json"] = dump({"about": "Cases for editor 2.14.0 object templates; the pinned parts are in parts/. Expected results are in oracle.json.",
                              "checks": [{"id": "valid-" + n, "document": f"valid/{n}.json"} for n in VALID]
                                        + [{"id": "other-" + n, "document": f"others/{n}.json"} for n in OTHERS]
                                        + [{"id": "refused-" + n, "document": f"refused/{n}.json"} for n in REFUSED],
                              "evaluations": [dict(e, template=f"valid/{e['template']}.json") for e in EVALUATIONS],
                              "comparisons": COMPARISONS})
    return out


def main(check):
    stale = []
    for rel, text in files().items():
        p = OUT/rel
        if check:
            if not p.exists() or p.read_text(encoding="utf-8") != text: stale.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8", newline="\n")
    if stale: print("out of date:", *stale); return 1
    return 0


if __name__ == "__main__": sys.exit(main("--check" in sys.argv))
