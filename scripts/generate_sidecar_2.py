"""Editor documents for the sidecar schema version 2 cases (fixtures/solution-intake/sidecar-2).

Written by Tyr. The review decisions are the five decisions about the synthetic-kepware-like snapshot in
generation-contract-2.7.0/decisions-kep.json, one file each, in chain order; `other-decision.json` is the first decision
about another snapshot (compare-2.7.0/decisions-a.json). The assessments judge the endpoint n.k-d1-speed of the same
snapshot: a1 with no decision, a2 later and referring to the first two decisions, and a-bad-closure, whose closure leaves
out a node. `--check` fails when a generated file is out of date. Expected results live in oracle.json, written
separately.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii

F = R/"fixtures/solution-intake"; OUT = F/"sidecar-2"
SET = F/"synthetic-1.1.0/synthetic-kepware-like"
ENDPOINT = "n.k-d1-speed"


def text(doc): return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def stamp(doc): doc["digest"] = ii.digest(doc); ii.check(doc); return doc


def axis(status, basis): return {"status": status, "basis": basis, "blockers": []}


def assessment(name, decisions, at, drop=None):
    snapshot = ii.load(SET/"interpretation-snapshot.json"); profile = ii.load(SET/"interpretation-profile.json")
    c = cl.closure(snapshot, ENDPOINT, profile["body"]["limits"]["maxReferenceDepth"])
    nodes = [n for n in c["nodeIds"] if n != drop]
    doc = {"kind": "endpoint-assessment", "contractVersion": "2.0.0", "id": "synthetic/sidecar-2/" + name, "version": "1.0.0",
           "body": {"snapshotRef": ii._pin(snapshot), "endpoint": {"nodeId": ENDPOINT},
                    "closure": {"nodeIds": nodes, "edgeIds": c["edgeIds"], "completeness": c["completeness"],
                                "basis": "the reference chain to the channel is resolved"},
                    "axes": {"capture": axis("unknown", "the snapshot's coverage is unknown"),
                             "structure": axis("complete", "address and scale are read; the references are resolved"),
                             "representation": axis("conditional", "the scale is not compared"),
                             "virtualEquivalence": axis("not-tested", "no virtual case yet"),
                             "meaning": axis("reviewer-confirmed" if decisions else "unconfirmed",
                                             "the first two decisions" if decisions else "no decision yet"),
                             "approval": axis("not-submitted", "nothing has been sent to Bifrost")},
                    "decisionRefs": [ii._pin(d) for d in decisions], "assessedAt": at}}
    return stamp(doc)


def files():
    kep = json.loads((F/"generation-contract-2.7.0/decisions-kep.json").read_text(encoding="utf-8"))
    other = json.loads((F/"compare-2.7.0/decisions-a.json").read_text(encoding="utf-8"))[0]
    out = {f"decisions/d{i}.json": d for i, d in enumerate(kep, 1)}
    out["decisions/other-decision.json"] = other
    out["assessments/a1.json"] = assessment("assessment-speed-1", [], "2026-12-18T00:01:00Z")
    out["assessments/a2.json"] = assessment("assessment-speed-2", kep[:2], "2026-12-18T00:02:00Z")
    out["assessments/a-bad-closure.json"] = assessment("assessment-speed-bad", [], "2026-12-18T00:03:00Z", drop="n.k-dev1")
    return {k: text(v) for k, v in out.items()}


def main():
    check = "--check" in sys.argv; stale = []
    for rel, body in files().items():
        p = OUT/rel
        if check:
            if not p.exists() or p.read_text(encoding="utf-8") != body: stale.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(body, encoding="utf-8", newline="\n")
    if stale: print("out of date:", ", ".join(stale)); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
