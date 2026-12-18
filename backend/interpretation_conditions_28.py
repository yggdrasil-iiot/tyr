"""Editor 2.8.0: a bounded, stateless condition rule, checked and evaluated in Tyr's virtual preview only.

A rule chooses one output value from typed inputs through comparisons, not/and/or and ordered branches with a required
otherwise. It is not a wire document: nothing here adopts, submits or lowers a rule to the wire bounded-selector. An
input that fails is never replaced by a default; the result is blocked. Rules: fixtures/solution-intake/condition-rule-2.8.0.
"""
import re
from datetime import datetime
from decimal import Decimal

import interpretation_intake as ii
from interpretation_intake import Violation

VERSION = "2.8.0"
KIND = "condition-rule"
MAX_DEPTH = 8
DECIMAL = re.compile(r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$")
ORDERED = {"lt", "le", "gt", "ge"}


def form_ok(t, v):
    """Whether v has the value form of type t."""
    if t == "Boolean": return type(v) is bool
    if t == "Int32": return type(v) is int and -2**31 <= v <= 2**31 - 1
    if t == "Double": return isinstance(v, str) and bool(DECIMAL.match(v))
    return isinstance(v, str) and len(v) <= 200


def _operands(n):
    op = n["op"]
    if op == "compare": return [n["left"], n["right"]]
    if op == "not": return [n["arg"]]
    if op in ("and", "or"): return list(n["args"])
    return []


def _roots(b): return [x for br in b["branches"] for x in (br["when"], br["then"])] + [b["otherwise"]]


def check(doc):
    """The check of RULES.md section 2. Returns the summary of a rule that passes; raises Violation otherwise."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") != KIND: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, KIND)
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", doc["id"])
    b = doc["body"]
    names = [x["name"] for x in b["inputs"]]
    if len(set(names)) != len(names): raise Violation("condition.input-duplicate")
    ids = [n["id"] for n in b["nodes"]]
    if len(set(ids)) != len(ids): raise Violation("condition.node-duplicate")
    for r in b["required"]:
        if r not in names: raise Violation("condition.required-unknown", r)
    nodes = {n["id"]: n for n in b["nodes"]}; types = {x["name"]: x["type"] for x in b["inputs"]}
    for n in b["nodes"]:
        if n["op"] == "input" and n["input"] not in types: raise Violation("condition.reference-unknown", n["input"])
        for x in _operands(n):
            if x not in nodes: raise Violation("condition.reference-unknown", x)
    for x in _roots(b):
        if x not in nodes: raise Violation("condition.reference-unknown", x)
    _acyclic(nodes)
    reach = set(); stack = _roots(b)
    while stack:
        x = stack.pop()
        if x not in reach: reach.add(x); stack += _operands(nodes[x])
    for i in ids:
        if i not in reach: raise Violation("condition.node-unused", i)
    read = {n["input"] for n in b["nodes"] if n["op"] == "input"} | set(b["required"])
    for name in names:
        if name not in read: raise Violation("condition.input-unused", name)
    depth = {}
    def d(i):
        if i not in depth: depth[i] = 1 + max((d(x) for x in _operands(nodes[i])), default=0)
        return depth[i]
    deepest = max(d(x) for x in _roots(b))
    if deepest > MAX_DEPTH: raise Violation("condition.too-deep", str(deepest))
    ntype = _types(b, nodes, types)
    for br in b["branches"]:
        if ntype[br["when"]] != "Boolean": raise Violation("condition.when-type", br["when"])
    for x in [br["then"] for br in b["branches"]] + [b["otherwise"]]:
        if ntype[x] != b["output"]["type"]: raise Violation("condition.output-type", x)
    return {"ok": True, "inputs": sorted(names), "nodes": len(ids), "depth": deepest, "branches": len(b["branches"])}


def _acyclic(nodes):
    state = {}
    for start in nodes:
        stack = [(start, iter(_operands(nodes[start])))]; state.setdefault(start, 1)
        if state[start] == 2: continue
        while stack:
            i, it = stack[-1]; nxt = next(it, None)
            if nxt is None: state[i] = 2; stack.pop(); continue
            s = state.get(nxt, 0)
            if s == 1: raise Violation("condition.cycle", nxt)
            if s == 0: state[nxt] = 1; stack.append((nxt, iter(_operands(nodes[nxt]))))


def _types(b, nodes, types):
    """Node types in node list order, with the step-7 checks (const, compare, logic) for each node."""
    out = {}
    def t(i):
        if i in out: return out[i]
        n = nodes[i]; op = n["op"]
        if op == "input": r = types[n["input"]]
        elif op == "const": r = n["type"]
        else:
            ts = [t(x) for x in _operands(n)]
            if op == "compare":
                if ts[0] != ts[1]: raise Violation("condition.compare-types", i)
                if n["operator"] in ORDERED and ts[0] in ("Boolean", "String"): raise Violation("condition.compare-operator", i)
            elif any(x != "Boolean" for x in ts): raise Violation("condition.logic-type", i)
            r = "Boolean"
        out[i] = r; return r
    for n in b["nodes"]:
        if n["op"] == "const" and not form_ok(n["type"], n["value"]): raise Violation("condition.const-type", n["id"])
    for n in b["nodes"]: t(n["id"])
    return out


# ---- evaluation (RULES.md section 3); the rule must have passed check() ----

def _time(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _reason(name, t, sample, at, max_age):
    if sample is None: return "input-missing:" + name
    if not isinstance(sample, dict) or not form_ok(t, sample.get("value")): return "input-type:" + name
    if sample.get("quality") != "good": return "input-bad:" + name
    age = at - _time(sample["observedAt"])
    if age.total_seconds() < 0: return "input-future:" + name
    if age.total_seconds() * 1000 > max_age: return "input-stale:" + name
    return None


def evaluate(doc, case):
    """One case against one checked rule: a value, blocked with reasons, or a refused case."""
    b = doc["body"]; types = {x["name"]: x["type"] for x in b["inputs"]}; samples = case["inputs"]
    if any(k not in types for k in samples): return {"status": "refused", "code": "case.input-unknown"}
    nodes = {n["id"]: n for n in b["nodes"]}; at = _time(case["evaluatedAt"]); out_type = b["output"]["type"]
    reasons = {n: _reason(n, t, samples.get(n), at, b["time"]["maxAgeMs"]) for n, t in types.items()}

    def reads(i):
        n = nodes[i]
        if n["op"] == "input": return {n["input"]}
        return set().union(set(), *[reads(x) for x in _operands(n)])

    def value(i):
        n = nodes[i]; op = n["op"]
        if op == "input": return samples[n["input"]]["value"]
        if op == "const": return n["value"]
        vs = [value(x) for x in _operands(n)]
        if op == "not": return not vs[0]
        if op == "and": return all(vs)
        if op == "or": return any(vs)
        a, c = vs
        if _num(nodes, n["left"], types): a, c = Decimal(a), Decimal(c)
        return {"eq": a == c, "ne": a != c, "lt": a < c, "le": a <= c, "gt": a > c, "ge": a >= c}[n["operator"]]

    evaluated = set()
    def blocked():
        bad = sorted(reasons[n] for n in evaluated if reasons[n])
        return {"status": "blocked", "value": None, "type": out_type, "branch": None, "evaluated": sorted(evaluated), "reasons": bad} if bad else None

    chosen = None
    if b["evaluation"] == "eager":
        evaluated |= set(types)
        if blocked(): return blocked()
        chosen = next((k for k, br in enumerate(b["branches"]) if value(br["when"])), "otherwise")
    else:
        evaluated |= set(b["required"])
        if blocked(): return blocked()
        for k, br in enumerate(b["branches"]):
            evaluated |= reads(br["when"])
            if blocked(): return blocked()
            if value(br["when"]):
                evaluated |= reads(br["then"]); chosen = k; break
        else:
            evaluated |= reads(b["otherwise"]); chosen = "otherwise"
        if blocked(): return blocked()
    times = [_time(samples[n]["observedAt"]) for n in evaluated]
    if len(times) >= 2 and (max(times) - min(times)).total_seconds() * 1000 > b["time"]["maxSkewMs"]:
        return {"status": "blocked", "value": None, "type": out_type, "branch": None, "evaluated": sorted(evaluated), "reasons": ["skew-exceeded"]}
    node = b["otherwise"] if chosen == "otherwise" else b["branches"][chosen]["then"]
    return {"status": "value", "value": value(node), "type": out_type, "branch": chosen, "evaluated": sorted(evaluated), "reasons": []}


def _num(nodes, i, types):
    """Whether node i is a Double (the only string-valued numeric type); compare operands share one type."""
    n = nodes[i]
    return (types[n["input"]] if n["op"] == "input" else n.get("type")) == "Double"
