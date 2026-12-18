"""Synthetic fixtures for editor 2.8.0 condition rules (P4-F stage C, C1a).

Written by Tyr: six valid rules, refused variants with one violation each, and the check and evaluation cases.
No product file. `--check` fails when a generated file is out of date. Expected results live in oracle.json, written
separately from the rules without reading the implementation.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend")]
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/condition-rule-2.8.0"
TIME = {"maxAgeMs": 1000, "maxSkewMs": 500}
AT = "2026-12-18T00:00:01.000Z"
OBS = "2026-12-18T00:00:00.800Z"


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def inp(i, name): return {"id": i, "op": "input", "input": name}
def const(i, t, v): return {"id": i, "op": "const", "type": t, "value": v}
def cmp(i, o, a, b): return {"id": i, "op": "compare", "operator": o, "left": a, "right": b}


def rule(rid, inputs, out, evaluation, required, nodes, branches, otherwise):
    return stamp({"kind": "condition-rule", "contractVersion": "2.8.0", "id": "syn-c28." + rid, "version": "1.0.0",
                  "body": {"inputs": [{"name": n, "type": t} for n, t in inputs], "output": {"type": out}, "evaluation": evaluation,
                           "required": required, "time": dict(TIME), "nodes": nodes,
                           "branches": [{"when": w, "then": t} for w, t in branches], "otherwise": otherwise}})


def op_state(rid, evaluation, required):
    return rule(rid, [("alarmActive", "Boolean"), ("running", "Boolean")], "Int32", evaluation, required,
                [inp("in-alarm", "alarmActive"), inp("in-running", "running"), const("c-fault", "Int32", 2), const("c-run", "Int32", 1), const("c-stop", "Int32", 0)],
                [("in-alarm", "c-fault"), ("in-running", "c-run")], "c-stop")


VALID = {
    "op-state-lazy": op_state("op-state-lazy", "lazy", []),
    "op-state-eager": op_state("op-state-eager", "eager", []),
    "op-state-frame": op_state("op-state-frame", "lazy", ["running"]),
    "threshold": rule("threshold", [("temperature", "Double"), ("limit", "Double"), ("mode", "String")], "String", "lazy", [],
                      [inp("in-temp", "temperature"), inp("in-limit", "limit"), inp("in-mode", "mode"), const("c-auto", "String", "auto"),
                       cmp("hot", "gt", "in-temp", "in-limit"), cmp("auto", "eq", "in-mode", "c-auto"), {"id": "hot-auto", "op": "and", "args": ["hot", "auto"]},
                       const("c-high", "String", "HIGH"), const("c-normal", "String", "NORMAL")],
                      [("hot-auto", "c-high")], "c-normal"),
    "count-band": rule("count-band", [("count", "Int32")], "Int32", "lazy", [],
                       [inp("in-count", "count"), const("c-zero", "Int32", 0), const("c-hundred", "Int32", 100), const("c-minus", "Int32", -1),
                        cmp("negative", "lt", "in-count", "c-zero"), cmp("in-band", "le", "in-count", "c-hundred")],
                       [("negative", "c-minus"), ("in-band", "in-count")], "c-hundred"),
    "not-or": rule("not-or", [("a", "Boolean"), ("b", "Boolean")], "Boolean", "lazy", [],
                   [inp("in-a", "a"), inp("in-b", "b"), {"id": "not-a", "op": "not", "arg": "in-a"}, {"id": "either", "op": "or", "args": ["not-a", "in-b"]},
                    const("c-true", "Boolean", True), const("c-false", "Boolean", False)],
                   [("either", "c-true")], "c-false"),
}


def variant(base, change, restamp=True):
    d = copy.deepcopy(VALID[base]); change(d)
    return stamp(d) if restamp else d


def nodes(d): return d["body"]["nodes"]
def node(d, i): return next(n for n in nodes(d) if n["id"] == i)


def deep(d):
    b = d["body"]; b["inputs"] = [{"name": "a", "type": "Boolean"}]
    chain = [inp("n0", "a")] + [{"id": f"n{k}", "op": "not", "arg": f"n{k-1}"} for k in range(1, 9)]
    b["nodes"] = chain + [const("c-true", "Boolean", True), const("c-false", "Boolean", False)]
    b["branches"] = [{"when": "n8", "then": "c-true"}]; b["otherwise"] = "c-false"


def many(d):
    d["body"]["branches"] = [{"when": "in-alarm", "then": "c-fault"}] * 9


REFUSED = {
    "kind-unknown": lambda: variant("op-state-lazy", lambda d: d.__setitem__("kind", "generation-contract")),
    "version-unsupported": lambda: variant("op-state-lazy", lambda d: d.__setitem__("contractVersion", "2.7.0"), restamp=False),
    "non-integer-number": lambda: variant("op-state-lazy", lambda d: d["body"]["time"].__setitem__("maxAgeMs", 1000.5), restamp=False),
    "digest-mismatch": lambda: variant("op-state-lazy", lambda d: node(d, "c-fault").__setitem__("value", 3), restamp=False),
    "too-many-branches": lambda: variant("op-state-lazy", many),
    "state-previous-value": lambda: variant("op-state-lazy", lambda d: nodes(d).append({"id": "prev", "op": "previous", "input": "running"})),
    "selector-op": lambda: variant("op-state-lazy", lambda d: nodes(d).append({"id": "sel", "op": "bounded-selector", "index": "in-running", "candidates": ["c-run", "c-stop"]})),
    "input-duplicate": lambda: variant("op-state-lazy", lambda d: d["body"]["inputs"].append({"name": "running", "type": "Boolean"})),
    "node-duplicate": lambda: variant("op-state-lazy", lambda d: nodes(d).append(const("c-stop", "Int32", 3))),
    "required-unknown": lambda: variant("op-state-lazy", lambda d: d["body"].__setitem__("required", ["speed"])),
    "reference-unknown": lambda: variant("op-state-lazy", lambda d: d["body"].__setitem__("otherwise", "c-idle")),
    "reference-unknown-input": lambda: variant("op-state-lazy", lambda d: node(d, "in-running").__setitem__("input", "runing")),
    "cycle": lambda: variant("not-or", lambda d: node(d, "not-a").__setitem__("arg", "either")),
    "node-unused": lambda: variant("op-state-lazy", lambda d: nodes(d).append(const("c-idle", "Int32", 3))),
    "input-unused": lambda: variant("op-state-lazy", lambda d: d["body"]["inputs"].append({"name": "spare", "type": "Boolean"})),
    "too-deep": lambda: variant("not-or", deep),
    "const-type": lambda: variant("count-band", lambda d: node(d, "c-hundred").__setitem__("value", 2147483648)),
    "compare-types": lambda: variant("count-band", lambda d: node(d, "c-zero").update({"type": "Double", "value": "0"})),
    "compare-operator": lambda: variant("threshold", lambda d: node(d, "auto").__setitem__("operator", "lt")),
    "logic-type": lambda: variant("threshold", lambda d: node(d, "hot-auto").__setitem__("args", ["hot", "auto", "in-temp"])),
    "when-type": lambda: variant("threshold", lambda d: d["body"]["branches"].insert(0, {"when": "in-temp", "then": "c-high"})),
    "output-type": lambda: variant("op-state-lazy", lambda d: node(d, "c-fault").update({"type": "String", "value": "FAULT"})),
}


def s(value, obs=OBS, quality="good"): return {"value": value, "quality": quality, "observedAt": obs}
STALE, FUTURE, EARLY, LATE = "2026-12-17T23:59:59.900Z", "2026-12-18T00:00:01.200Z", "2026-12-18T00:00:00.300Z", "2026-12-18T00:00:00.900Z"


def ev(cid, r, inputs): return {"id": cid, "rule": f"valid/{r}.json", "case": {"evaluatedAt": AT, "inputs": inputs}}


EVALUATIONS = [
    ev("lazy-alarm", "op-state-lazy", {"alarmActive": s(True), "running": s(True)}),
    ev("lazy-run", "op-state-lazy", {"alarmActive": s(False), "running": s(True)}),
    ev("lazy-stop", "op-state-lazy", {"alarmActive": s(False), "running": s(False)}),
    ev("lazy-alarm-bad", "op-state-lazy", {"alarmActive": s(True, quality="bad"), "running": s(True)}),
    ev("lazy-alarm-missing", "op-state-lazy", {"running": s(True)}),
    ev("lazy-alarm-running-bad", "op-state-lazy", {"alarmActive": s(True), "running": s(True, quality="bad")}),
    ev("lazy-running-stale", "op-state-lazy", {"alarmActive": s(False), "running": s(True, obs=STALE)}),
    ev("lazy-alarm-future", "op-state-lazy", {"alarmActive": s(True, obs=FUTURE), "running": s(True)}),
    ev("lazy-skew", "op-state-lazy", {"alarmActive": s(False, obs=EARLY), "running": s(True, obs=LATE)}),
    ev("lazy-skew-unread", "op-state-lazy", {"alarmActive": s(True, obs=EARLY), "running": s(True, obs=LATE)}),
    ev("lazy-alarm-type", "op-state-lazy", {"alarmActive": s(1), "running": s(True)}),
    ev("lazy-unknown-input", "op-state-lazy", {"alarmActive": s(True), "running": s(True), "speed": s(5)}),
    ev("eager-alarm", "op-state-eager", {"alarmActive": s(True), "running": s(False)}),
    ev("eager-alarm-running-bad", "op-state-eager", {"alarmActive": s(True), "running": s(True, quality="bad")}),
    ev("eager-both-bad", "op-state-eager", {"alarmActive": s(True, quality="bad"), "running": s(True, obs=STALE)}),
    ev("frame-alarm-running-bad", "op-state-frame", {"alarmActive": s(True), "running": s(True, quality="bad")}),
    ev("frame-alarm", "op-state-frame", {"alarmActive": s(True), "running": s(False)}),
    ev("threshold-high", "threshold", {"temperature": s("80.5"), "limit": s("80.0"), "mode": s("auto")}),
    ev("threshold-manual", "threshold", {"temperature": s("80.5"), "limit": s("80.0"), "mode": s("manual")}),
    ev("threshold-equal", "threshold", {"temperature": s("80"), "limit": s("80.00"), "mode": s("auto")}),
    ev("threshold-temp-bad", "threshold", {"temperature": s("95.0", quality="bad"), "limit": s("80.0"), "mode": s("auto")}),
    ev("threshold-mode-missing", "threshold", {"temperature": s("95.0"), "limit": s("80.0")}),
    ev("threshold-float-sample", "threshold", {"temperature": s(95), "limit": s("80.0"), "mode": s("auto")}),
    ev("count-negative", "count-band", {"count": s(-5)}),
    ev("count-inside", "count-band", {"count": s(42)}),
    ev("count-edge", "count-band", {"count": s(100)}),
    ev("count-above", "count-band", {"count": s(101)}),
    ev("count-overflow", "count-band", {"count": s(2147483648)}),
    ev("not-or-false", "not-or", {"a": s(True), "b": s(False)}),
    ev("not-or-not-a", "not-or", {"a": s(False), "b": s(False)}),
    ev("not-or-b", "not-or", {"a": s(True), "b": s(True)}),
]


def files():
    out = {"valid/" + k + ".json": dump(v) for k, v in VALID.items()}
    out.update({"refused/" + k + ".json": dump(f()) for k, f in REFUSED.items()})
    out["refused/not-an-object.json"] = dump([])
    checks = [{"id": p[:-5].replace("/", "-"), "document": p} for p in sorted(out)]
    out["cases.json"] = dump({"about": "Cases for editor 2.8.0 condition rules; expected results are in oracle.json.", "checks": checks, "evaluations": EVALUATIONS})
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
