"""Synthetic fixtures for editor 2.15.0 template changes and object applications (P4-F stage C, C3b).

Written by Tyr: revisions of the C3a MES template following docs/CANONICAL-SEMANTICS-AND-GENERATION.md section 6 (a PLC
address change, a rule written another way, eager evaluation, the alarm and run priority swapped, a counter scope change, a
derivation kind change, new URIs, a record age limit change), the change documents between them, refused variants with one
violation each, and applications of the template to two machines. No product file and no database. `--check` fails when a
generated file is out of date. Expected results live in oracle.json, written separately.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_template_changes_215 as tc
import generate_object_templates_214 as g214

OUT = R/"fixtures/solution-intake/template-change-2.15.0"
SRC = R/"fixtures/solution-intake"
AT, T = g214.AT, g214.T
dump, stamp, pin = g214.dump, g214.stamp, g214.pin


def load(p): return json.loads((SRC/p).read_text(encoding="utf-8"))


WORK_ORDER, LAZY = g214.WORK_ORDER, g214.OP_STATE
EAGER = load("condition-rule-2.8.0/valid/op-state-eager.json")


def part(base, pid, change):
    d = copy.deepcopy(base); d["id"] = "syn-t215." + pid; change(d["body"]); return stamp(d)


def run_first(b): b["branches"] = list(reversed(b["branches"]))


def equivalent(b):
    # alarm -> 2; running and not alarm -> 1; otherwise 0: the same table as alarm first, written another way.
    b["nodes"] += [{"id": "n-not-alarm", "op": "not", "arg": "in-alarm"}, {"id": "n-run-only", "op": "and", "args": ["in-running", "n-not-alarm"]}]
    b["branches"] = [{"when": "n-run-only", "then": "c-run"}, {"when": "in-alarm", "then": "c-fault"}]


def good_qty(b): b["fields"].append({"name": "goodQty", "type": "Int32", "nullable": False})
def slow(b): b["time"]["maxAgeMs"] = 2000


PARTS = {"orders": WORK_ORDER, "state-lazy": LAZY, "state-eager": EAGER,
         "state-run-first": part(LAZY, "state-run-first", run_first), "state-equivalent": part(LAZY, "state-equivalent", equivalent),
         "orders-good-qty": part(WORK_ORDER, "orders-good-qty", good_qty), "orders-slow": part(WORK_ORDER, "orders-slow", slow)}
A = g214.A


def tpl(version, change=None, orders=WORK_ORDER, state=LAZY, names=A, tid="mes"):
    d = g214.template("x", names, orders, state); d["id"] = "syn-t215." + tid; d["version"] = version
    if change: change(d["body"])
    return stamp(d)


def member(b, n): return next(m for m in b["members"] if m["name"] == n)
def der(b, n): return next(d for d in b["derive"] if d["member"] == n)
def scope_unknown(b): b["slots"][0]["scope"] = "unknown"
def uri(n, new): return lambda b: member(b, n).update(semanticId=new)
def from_field(b): b["derive"][3] = {"member": "goodCount", "from": "record-field", "field": "goodQty"}
def both(*fs): return lambda b: [f(b) for f in fs]
def drop_product(b):
    b["members"] = [m for m in b["members"] if m["name"] != "productCode"]; b["derive"] = [d for d in b["derive"] if d["member"] != "productCode"]


ADDR = dict(A, completedCount="doneCount")
TEMPLATES = {
    "v1.0.0": tpl("1.0.0"),
    "v1.0.1-same": tpl("1.0.1"),
    "v1.1.0-address": tpl("1.1.0", names=ADDR),
    "v1.2.0-equivalent-rule": tpl("1.2.0", state=PARTS["state-equivalent"]),
    "v1.3.0-eager": tpl("1.3.0", state=EAGER),
    "v1.4.0-run-first": tpl("1.4.0", state=PARTS["state-run-first"]),
    "v1.5.0-run-first-new-uri": tpl("1.5.0", uri("operationState", "urn:example:mes:operationStateRunFirst"), state=PARTS["state-run-first"]),
    "v1.6.0-scope-unknown": tpl("1.6.0", scope_unknown),
    "v1.7.0-good-from-field": tpl("1.7.0", from_field, orders=PARTS["orders-good-qty"]),
    "v1.8.0-good-from-field-new-uri": tpl("1.8.0", both(from_field, uri("goodCount", "urn:example:mes:goodCountReported")), orders=PARTS["orders-good-qty"]),
    "v1.9.0-slow-record": tpl("1.9.0", orders=PARTS["orders-slow"]),
    "v2.0.0-no-product": tpl("2.0.0", drop_product),
    "other-template": tpl("1.0.0", tid="mes-other"),
    "v1.10.0-unit": tpl("1.10.0", lambda b: member(b, "goodCount").update(unit="pcs")),
}
INVALID = {"v1.11.0-lifetime": tpl("1.11.0", lambda b: b["slots"][0].update(scope="lifetime"))}  # fails the 2.14.0 check
MEMBERS = [m["name"] for m in TEMPLATES["v1.0.0"]["body"]["members"]]


def change(cid, to, rename=None, declared=None, fr="v1.0.0", tamper=None, restamp=True):
    a, z = TEMPLATES[fr], (TEMPLATES | INVALID)[to]; rename = {} if rename is None else rename
    dec = {m: "kept" for m in MEMBERS} | (declared or {})
    try: members = tc.classify(a, z, ALL_PARTS, rename)
    except Exception: members = [{"member": m, "change": "unchanged", "requires": [], "equivalence": None} for m in MEMBERS]
    d = {"kind": "template-change", "contractVersion": "2.15.0", "id": "syn-c215." + cid, "version": "1.0.0",
         "body": {"from": pin(a), "to": pin(z), "rename": rename, "declared": dec, "members": members}}
    if tamper: tamper(d)
    return stamp(d) if restamp else d


ALL_PARTS = {(d["kind"], d["id"], d["version"]): d for d in list(PARTS.values()) + list(TEMPLATES.values()) + list(INVALID.values())}


def entry(d, n): return next(e for e in d["body"]["members"] if e["member"] == n)


VALID = {
    "unchanged": change("unchanged", "v1.0.1-same"),
    "address": change("address", "v1.1.0-address", {"completedCount": "doneCount"}),
    "equivalent-rule": change("equivalent-rule", "v1.2.0-equivalent-rule"),
    "eager": change("eager", "v1.3.0-eager"),
    "priority-new-uri": change("priority-new-uri", "v1.5.0-run-first-new-uri", declared={"operationState": "changed"}),
    "derivation-new-uri": change("derivation-new-uri", "v1.8.0-good-from-field-new-uri", declared={"goodCount": "changed"}),
    "slow-record": change("slow-record", "v1.9.0-slow-record"),
    "address-without-rename": change("address-without-rename", "v1.1.0-address"),
}
REFUSED = {
    "not-an-object": ["not a change"],
    "kind-unknown": change("kind-unknown", "v1.1.0-address", {"completedCount": "doneCount"}, tamper=lambda d: d.update(kind="template-diff")),
    "version-unsupported": change("version-unsupported", "v1.1.0-address", {"completedCount": "doneCount"}, tamper=lambda d: d.update(contractVersion="2.14.0")),
    "schema-change-unknown": change("schema-change-unknown", "v1.1.0-address", {"completedCount": "doneCount"}, tamper=lambda d: entry(d, "goodCount").update(change="cosmetic")),
    "digest-mismatch": change("digest-mismatch", "v1.1.0-address", {"completedCount": "doneCount"}) | {"version": "1.0.1"},
    "pin-digest": change("pin-digest", "v1.1.0-address", {"completedCount": "doneCount"}, tamper=lambda d: d["body"]["to"].update(digest="0" * 64)),
    "same-template": change("same-template", "v1.0.0"),
    "other-template": change("other-template", "other-template"),
    "members-differ": change("members-differ", "v2.0.0-no-product"),
    "declared-missing": change("declared-missing", "v1.1.0-address", {"completedCount": "doneCount"}, tamper=lambda d: d["body"]["declared"].pop("productCode")),
    "classification-tampered": change("classification-tampered", "v1.1.0-address", {"completedCount": "doneCount"},
                                      tamper=lambda d: entry(d, "goodCount").update(change="unchanged", requires=[])),
    "requires-tampered": change("requires-tampered", "v1.2.0-equivalent-rule", tamper=lambda d: entry(d, "operationState").update(requires=["new-template-pin"])),
    "equivalence-tampered": change("equivalence-tampered", "v1.3.0-eager", tamper=lambda d: entry(d, "operationState").update(equivalence="not-computed")),
    "priority-same-uri": change("priority-same-uri", "v1.4.0-run-first", declared={"operationState": "changed"}),
    "scope-same-uri": change("scope-same-uri", "v1.6.0-scope-unknown"),
    "derivation-same-uri": change("derivation-same-uri", "v1.7.0-good-from-field", declared={"goodCount": "changed"}),
    "declared-changed-address": change("declared-changed-address", "v1.1.0-address", {"completedCount": "doneCount"}, declared={"goodCount": "changed"}),
    "declared-kept-new-uri": change("declared-kept-new-uri", "v1.5.0-run-first-new-uri"),
    "unit-same-uri": change("unit-same-uri", "v1.10.0-unit"),
    "to-invalid-template": change("to-invalid-template", "v1.11.0-lifetime"),
}

ADDRESSES = {"completedCount": "PLC1/DB10.DBW4", "running": "PLC1/DB10.DBX0.0", "alarmActive": "PLC1/DB10.DBX0.1"}


def app(aid, version, template, ident="EQ-01", key="WO-100", addresses=None, bindings=None, restamp=True, tamper=None):
    d = {"kind": "object-application", "contractVersion": "2.15.0", "id": "syn-a215." + aid, "version": version,
         "body": {"template": pin(TEMPLATES[template]), "equipment": "virtual press " + ident, "bindings": {"equipmentIdentity": ident} if bindings is None else bindings,
                  "key": {"workOrderId": key}, "addresses": dict(ADDRESSES) if addresses is None else addresses}}
    if tamper: tamper(d)
    return stamp(d) if restamp else d


MOVED_ADDR = {"doneCount": "PLC1/DB10.DBW4", "running": "PLC1/DB10.DBX0.0", "alarmActive": "PLC1/DB10.DBX0.1"}
APPLICATIONS = {
    "eq01-1.0.0": app("eq01", "1.0.0", "v1.0.0"),
    "eq01-1.0.1-rewired": app("eq01", "1.0.1", "v1.0.0", addresses=dict(ADDRESSES, completedCount="PLC1/DB12.DBW8")),
    "eq01-1.1.0-address": app("eq01", "1.1.0", "v1.1.0-address", addresses=MOVED_ADDR),
    "eq01-1.2.0-moved": app("eq01", "1.2.0", "v1.0.0", ident="EQ-02"),
    "eq01-1.3.0-run-first": app("eq01", "1.3.0", "v1.5.0-run-first-new-uri"),
    "eq02-1.0.0": app("eq02", "1.0.0", "v1.0.0", ident="EQ-02", key="WO-200"),
}
APP_REFUSED = {
    "binding-missing": app("bad", "1.0.0", "v1.0.0", bindings={}),
    "binding-fixed": app("bad", "1.0.0", "v1.0.0", bindings={"equipmentIdentity": "EQ-01", "runCode": 1}),
    "binding-type": app("bad", "1.0.0", "v1.0.0", bindings={"equipmentIdentity": 1}),
    "key-field": app("bad", "1.0.0", "v1.0.0", tamper=lambda d: d["body"].update(key={"orderNo": "WO-100"})),
    "key-empty": app("bad", "1.0.0", "v1.0.0", key=""),
    "address-missing": app("bad", "1.0.0", "v1.0.0", addresses={"completedCount": "PLC1/DB10.DBW4", "running": "PLC1/DB10.DBX0.0"}),
    "template-stale": app("bad", "1.0.0", "v1.0.0", tamper=lambda d: d["body"]["template"].update(digest=TEMPLATES["v1.0.1-same"]["digest"])),
    "digest-mismatch": app("bad", "1.0.0", "v1.0.0") | {"version": "1.0.1"},
}


def s(v, at=T, q="good"): return {"value": v, "quality": q, "observedAt": at}
ROWS = [{"workOrderId": "WO-100", "equipmentId": "EQ-01", "productCode": "PRODUCT-A", "rejectedCount": 10},
        {"workOrderId": "WO-200", "equipmentId": "EQ-02", "productCode": "PRODUCT-B", "rejectedCount": 4}]
ALL = {m: "confirmed" for m in MEMBERS}


def run(rid, application, slots, meaning=None):
    return {"id": rid, "application": f"applications/{application}.json",
            "case": {"evaluatedAt": AT, "slots": slots, "result": {"capturedAt": T, "quality": "good", "rows": copy.deepcopy(ROWS)},
                     "declarations": {"counter-scope": "confirmed"}, "meaning": ALL if meaning is None else meaning}}


BASE = {"completedCount": s(1000), "running": s(True), "alarmActive": s(True)}
RUNS = [
    run("eq01-alarm-and-run", "eq01-1.0.0", BASE),
    run("eq01-run-first-alarm-and-run", "eq01-1.3.0-run-first", BASE),
    run("eq01-address-renamed-slot", "eq01-1.1.0-address", {"doneCount": s(1000), "running": s(True), "alarmActive": s(True)}),
    run("eq01-address-old-slot-name", "eq01-1.1.0-address", BASE),
    run("eq02-own-order", "eq02-1.0.0", {"completedCount": s(50), "running": s(True), "alarmActive": s(False)}),
]
COMPARES = [
    {"id": "rewired", "old": "eq01-1.0.0", "new": "eq01-1.0.1-rewired", "change": None},
    {"id": "address-template", "old": "eq01-1.0.0", "new": "eq01-1.1.0-address", "change": "valid/address.json"},
    {"id": "address-template-without-change", "old": "eq01-1.0.0", "new": "eq01-1.1.0-address", "change": None},
    {"id": "address-template-wrong-change", "old": "eq01-1.0.0", "new": "eq01-1.1.0-address", "change": "valid/eager.json"},
    {"id": "moved", "old": "eq01-1.0.0", "new": "eq01-1.2.0-moved", "change": None},
    {"id": "new-uri-template", "old": "eq01-1.0.0", "new": "eq01-1.3.0-run-first", "change": "valid/priority-new-uri.json"},
    {"id": "same-version", "old": "eq01-1.0.0", "new": "eq01-1.0.0", "change": None},
    {"id": "backwards", "old": "eq01-1.1.0-address", "new": "eq01-1.0.0", "change": None},
    {"id": "other-application", "old": "eq01-1.0.0", "new": "eq02-1.0.0", "change": None},
]


def files():
    out = {}
    for n, d in PARTS.items(): out[f"parts/{n}.json"] = dump(d)
    for n, d in TEMPLATES.items(): out[f"templates/{n}.json"] = dump(d)
    for n, d in INVALID.items(): out[f"templates-invalid/{n}.json"] = dump(d)
    for n, d in VALID.items(): out[f"valid/{n}.json"] = dump(d)
    for n, d in REFUSED.items(): out[f"refused/{n}.json"] = dump(d)
    for n, d in APPLICATIONS.items(): out[f"applications/{n}.json"] = dump(d)
    for n, d in APP_REFUSED.items(): out[f"applications-refused/{n}.json"] = dump(d)
    out["cases.json"] = dump({"about": "Cases for editor 2.15.0 template changes and object applications; parts/, templates/ and templates-invalid/ hold every pinned document; templates-invalid/ fails the 2.14.0 check. Expected results are in oracle.json.",
                              "changes": [{"id": "valid-" + n, "document": f"valid/{n}.json"} for n in VALID] + [{"id": "refused-" + n, "document": f"refused/{n}.json"} for n in REFUSED],
                              "applications": [{"id": "valid-" + n, "document": f"applications/{n}.json"} for n in APPLICATIONS]
                                              + [{"id": "refused-" + n, "document": f"applications-refused/{n}.json"} for n in APP_REFUSED],
                              "runs": RUNS,
                              "compares": [dict(c, old=f"applications/{c['old']}.json", new=f"applications/{c['new']}.json") for c in COMPARES]})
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
