"""Synthetic fixtures for editor 2.16.0 conversion plans (P4-F stage C, C4a).

Written by Tyr: one plan per subject, for merged generation contracts (2.3.0 to 2.7.0, 2.11.0, 2.12.0) with and without
their merged virtual runs and for the C3a object template, plans with one violation each, and plans checked against
documents that have changed since. Subjects and runs are read from their own fixture folders, never copied. No product
file and no database. `--check` fails when a generated file is out of date. Expected results live in oracle.json,
written separately.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_conversion_plans_216 as cp

OUT = R/"fixtures/solution-intake/conversion-plan-2.16.0"
SRC = R/"fixtures/solution-intake"
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
UNPINNED = ("value-graph", "synthetic/c4a/unpinned-graph", "1.0.0")


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc


def subject(spec):
    """The subject, what its check is given, and the run, for a spec of cases.json (the current documents)."""
    run = ii.load(SRC/spec["run"]) if spec.get("run") else None
    if "template" in spec:
        parts = {(d["kind"], d["id"], d["version"]): d for d in (ii.load(p) for p in sorted((SRC/spec["parts"]).glob("*.json")))}
        return ii.load(SRC/spec["template"]), {"parts": parts}, run
    F = SRC/spec["folder"]; meta = json.loads((F/"cases.json").read_text(encoding="utf-8"))
    case = next(c for c in meta["cases"] if c["case"] == spec["case"])
    s, b, p = (ii.load(F/case.get("set", meta.get("set", "set"))/f"{k}.json") for k in DOCS)
    wire = {(e["kind"], e["id"], e["version"]): (F/"wire"/e["file"]).read_bytes() for e in json.loads((F/"wire/manifest.json").read_text(encoding="utf-8"))}
    if spec.get("extraWire"): wire[UNPINNED] = b'{"synthetic": "a wire document no contract pins"}'
    inputs = {"snapshot": s, "bundle": b, "profile": p, "decisions": ii.load(F/case.get("decisions", meta.get("decisions", "decisions.json"))),
              "context": ii.load(F/(spec.get("context") or case["context"]))}
    contract = ii.load(F/case["contract"])
    if spec.get("editReason"): contract["body"]["claimAccounts"][0]["reason"] += " (edited)"; stamp(contract)
    if spec.get("editRun"): run["body"]["cases"][0]["expected"]["value"] = "0"; stamp(run)
    return contract, {"inputs": inputs, "wire": wire}, run


def G(folder, case, run=None, **extra): return {"folder": f"generation-contract-{folder}", "case": case, "run": run, **extra}
def V(version, name): return f"virtual-run-{version}/valid/{name}.json"


TEMPLATE = {"template": "object-template-2.14.0/valid/mes-a.json", "parts": "object-template-2.14.0/parts", "run": None}
SUBJECTS = {
    "g211-recipe-a-run": G("2.11.0", "recipe-a", V("2.13.0", "g211-recipe-a")),
    "g211-recipe-a": G("2.11.0", "recipe-a"),
    "g211-recipe-b": G("2.11.0", "recipe-b"),
    "g211-count-run": G("2.11.0", "count", V("2.13.0", "g211-count")),
    "g211-count": G("2.11.0", "count"),
    "g211-temp-scaled-run": G("2.11.0", "temp-scaled", V("2.13.0", "g211-temp-scaled")),
    "g212-select-run": G("2.12.0", "select", V("2.13.0", "g212-select")),
    "g23-temp-run": G("2.3.0", "temp", V("2.10.0", "g23-temp")),
    "g23-speed-run": G("2.3.0", "speed", V("2.10.0", "g23-speed")),
    "g23-reset": G("2.3.0", "reset"),
    "g23-contained": G("2.3.0", "contained-in-value"),
    "g24-temp-failed": G("2.4.0", "temp", V("2.10.0", "g24-temp")),
    "g26-drop": G("2.6.0", "drop"),
    "g27-y-count-run": G("2.7.0", "y-count", V("2.10.0", "g27-y-count")),
    "g27-x-temp-int-run": G("2.7.0", "x-temp-int", V("2.10.0", "g27-x-temp-int")),
    "t214-mes-a": TEMPLATE,
}
PLANS = {n: cp.build(f"synthetic/c4a/plan-{n}", *subject(s)) for n, s in SUBJECTS.items()}


def variant(base, change, restamp=True):
    d = copy.deepcopy(PLANS[base]); change(d)
    return stamp(d) if restamp else d


def axis(a, **kv): return lambda d: d["body"]["axes"][a].update(kv)
def body(**kv): return lambda d: d["body"].update(kv)
def both(*fs): return lambda d: [f(d) for f in fs]
def drop_loss(d):
    b = d["body"]; r = b["axes"]["representability"]
    r["reasons"] = [x for x in r["reasons"] if not x.startswith("interpretation-loss:")]
    b["blockers"] = [x for x in b["blockers"] if not x.startswith("interpretation-loss:")]


def g_run_digest(): return subject(dict(SUBJECTS["g211-recipe-a-run"], editRun=True))[2]["digest"]


OTHER_RUN = ii.load(SRC/V("2.13.0", "g211-count"))
REFUSED = {  # name: (plan, spec of the documents given)
    "kind-unknown": (variant("g211-recipe-a-run", lambda d: d.update(kind="generation-plan")), "g211-recipe-a-run"),
    "version-unsupported": (variant("g211-recipe-a-run", lambda d: d.update(contractVersion="2.15.0")), "g211-recipe-a-run"),
    "approval-granted": (variant("g211-recipe-a-run", axis("approval", status="approved")), "g211-recipe-a-run"),
    "subject-kind": (variant("g211-recipe-a-run", lambda d: d["body"]["subject"].update(kind="semantic-context")), "g211-recipe-a-run"),
    "digest-mismatch": (variant("g211-recipe-a-run", body(status="blocked"), restamp=False), "g211-recipe-a-run"),
    "run-of-other-contract": (variant("g211-recipe-a", body(run=cp.pin(OTHER_RUN))), dict(SUBJECTS["g211-recipe-a"], run=V("2.13.0", "g211-count"))),
    "template-with-run": (variant("t214-mes-a", body(run=cp.pin(OTHER_RUN))), dict(TEMPLATE, run=V("2.13.0", "g211-count"))),
    "result-digest": (variant("g23-reset", lambda d: d["body"]["basis"].update(resultDigest="0" * 64)), "g23-reset"),
    "workspace-on-blocked": (variant("g23-reset", lambda d: d["body"]["basis"].update(workspace=PLANS["g211-recipe-a-run"]["body"]["basis"]["workspace"])), "g23-reset"),
    "workspace-missing": (variant("g211-recipe-a-run", lambda d: d["body"]["basis"].update(workspace=None)), "g211-recipe-a-run"),
    "target-changed": (variant("g211-count-run", lambda d: d["body"]["target"].update(shape="sources")), "g211-count-run"),
    "target-on-template": (variant("t214-mes-a", body(target={"shape": "mapping"})), "t214-mes-a"),
    "status-candidate": (variant("g211-recipe-b", body(status="candidate")), "g211-recipe-b"),
    "loss-cleared": (variant("g211-temp-scaled-run", drop_loss), "g211-temp-scaled-run"),
    "virtual-cleared-without-run": (variant("g211-recipe-b", both(axis("virtualTest", status="passed-in-scope", reasons=[]), body(blockers=[], status="candidate"))), "g211-recipe-b"),
    "failed-run-as-passed": (variant("g24-temp-failed", lambda d: d["body"]["axes"]["virtualTest"].update(status="passed-in-scope")), "g24-temp-failed"),
    "reason-on-other-axis": (variant("g23-speed-run", lambda d: [d["body"]["axes"]["structure"].update(reasons=[]), d["body"]["axes"]["structure"].update(status="interpreted"),
                                                              d["body"]["axes"]["representability"]["reasons"].insert(0, "node-not-represented:n.p-deadband")]), "g23-speed-run"),
    "meaning-confirmed": (variant("g23-reset", lambda d: d["body"]["axes"]["meaning"].update(status="confirmed")), "g23-reset"),
    "template-representable": (variant("t214-mes-a", lambda d: [d["body"]["axes"]["representability"].update(status="representable", reasons=[]),
                                                              d["body"].update(blockers=[x for x in d["body"]["blockers"] if not x.startswith("editor-only:")])]), "t214-mes-a"),
    "blockers-short": (variant("g23-speed-run", lambda d: d["body"]["blockers"].pop()), "g23-speed-run"),
    "run-fails-own-check": (variant("g211-recipe-a-run", lambda d: d["body"]["run"].update(digest=g_run_digest())), dict(SUBJECTS["g211-recipe-a-run"], editRun=True)),
    "subject-check-refused": (PLANS["g211-recipe-a-run"], dict(SUBJECTS["g211-recipe-a-run"], context="contexts/count.json")),
}
STALE = {  # name: (plan, spec of the documents as they are now)
    "subject-replaced": ("g211-recipe-a", "g211-recipe-b"),
    "run-added": ("g211-recipe-a", "g211-recipe-a-run"),
    "run-removed": ("g211-recipe-a-run", "g211-recipe-a"),
    "run-replaced": ("g211-recipe-a-run", dict(SUBJECTS["g211-recipe-a-run"], run=V("2.13.0", "g211-count"))),
    "candidate-workspace-changed": ("g211-recipe-a-run", dict(SUBJECTS["g211-recipe-a-run"], extraWire=True)),
    "blocked-workspace-changed": ("g211-count-run", dict(SUBJECTS["g211-count-run"], extraWire=True)),
    "blocked-run-added": ("g211-count", "g211-count-run"),
    "blocked-run-removed": ("g211-count-run", "g211-count"),
    "blocked-subject-edited": ("g211-recipe-b", dict(SUBJECTS["g211-recipe-b"], editReason=True)),
}


SPLITS = {  # blockers a generation contract's check can give, including ones no merged fixture gives
    "closure": ["closure:unresolved-edge:e.a", "closure:unexplained-leaf:n.b", "virtual-equivalence-not-run"],
    "state": ["stateful:n.s", "state-unknown:n.t", "write:e.w", "inbound-write:e.i"],
    "unknown-prefix": ["record-selection-origin-unverified", "future-reason:x", "business-fit:disputed"],
    "every-axis": ["policy:time:unsupported", "contained:out-of-value:n.c", "closure:evaluation-cycle:n.d", "business-fit:unknown", "virtual-equivalence-not-run"],
    "empty": [],
}


def spec(s): return SUBJECTS[s] if isinstance(s, str) else s


def files():
    out = {}
    for n, d in PLANS.items(): out[f"valid/{n}.json"] = dump(d)
    for n, (d, _) in REFUSED.items(): out[f"refused/{n}.json"] = dump(d)
    cases = [{"id": "valid-" + n, "plan": f"valid/{n}.json", "given": SUBJECTS[n]} for n in PLANS]
    cases += [{"id": "refused-" + n, "plan": f"refused/{n}.json", "given": spec(s)} for n, (_, s) in REFUSED.items()]
    cases += [{"id": "stale-" + n, "plan": f"valid/{p}.json", "given": spec(s)} for n, (p, s) in STALE.items()]
    out["cases.json"] = dump({"about": "Cases for editor 2.16.0 conversion plans. `given` names the documents as they are now: a generation contract case of its own fixture folder (with `context` replacing its context `extraWire` adding one wire document no contract pins, `editReason` appending \" (edited)\" to the reason of the contract's first claim account and `editRun` setting the expected value of the run's first case to \"0\", each restamped) or the C3a template with its parts, and the virtual run, if any. Expected results are in oracle.json.",
                              "cases": cases, "splits": [{"id": "split-" + n, "blockers": b} for n, b in SPLITS.items()]})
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
