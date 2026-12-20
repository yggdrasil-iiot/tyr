"""Synthetic cases for conversion plans in the sidecar (P4-F stage C, C4b-2): plans computed from stored documents.

Written by Tyr: operation sequences over merged fixtures (the 2.11.0 and 2.3.0 generation contract sets, their
decisions, contexts, contracts and wire documents, the 2.13.0 and 2.10.0 virtual runs, a 2.3.0 semantic context with
its own wire documents, a merged 2.16.0 plan) and one variant built here (one more review decision on the 2.11.0
snapshot, appended to its chain). Every step that is not about plans reuses the harness of sidecar-4. No product file.
`--check` fails when a generated file is out of date. Expected results live in oracle.json, written separately.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import generate_sidecar_4 as s4

OUT = R/"fixtures/solution-intake/sidecar-4-plans"
G211, G23, SC23 = s4.G211, s4.G23, s4.SC23


def variants():
    chain = s4.load(f"{G211}/decisions.json"); last = chain[-1]
    d = copy.deepcopy(last); b = d["body"]
    d["id"] = last["id"] + "-again"; b["decidedAt"] = "2026-12-19T11:00:00Z"; b["previousDecisionDigest"] = last["digest"]
    b["reason"] += " Confirmed again after a second look."
    return {"variants/decision-extra.json": s4.stamp(d)}


E, R0, CHAIN, BASE = s4.E, s4.R0, s4.CHAIN, s4.BASE
CTX_A, REC_A, RUN_A = s4.CTX_A, s4.REC_A, s4.RUN_A
R1 = R0 + 3  # revision after CHAIN
CTX_C, REC_C, RUN_C = f"{G211}/contexts/count.json", f"{G211}/valid/count.json", "virtual-run-2.13.0/valid/g211-count.json"
T_CTX, T_REC, T_RUN = f"{G23}/contexts/temp.json", f"{G23}/valid/temp.json", "virtual-run-2.10.0/valid/g23-temp.json"


def P(key, rev, pid, subject, run=None, **extra):
    return {"op": "plan", "key": key, "expectedRevision": rev, "planId": pid, "subject": subject, "run": run, **extra}


A, B = "plans/recipe-a", "plans/recipe-a-no-run"
PA = P("p1", R1, A, REC_A, RUN_A)
CASES = [
    {"id": "plan-candidate", "steps": CHAIN + [PA, {"op": "status"}]},
    {"id": "plan-blocked", "steps": CHAIN + [P("p1", R1, B, REC_A), {"op": "status"}]},
    {"id": "plan-again", "steps": CHAIN + [PA, P("p2", R1 + 1, A, REC_A, RUN_A), PA, P("p3", R1 + 1, A, REC_A), P("p1", R1 + 1, A, REC_A, RUN_A),
                                          {"op": "status"}, P("p1", R1, A, REC_A), P("p2", R1 + 1, A, REC_A, RUN_A)]},
    {"id": "plan-shape", "steps": CHAIN + [P("p1", R1, "Plans/upper", REC_A), P("p1", R1, A, REC_A, subjectDrop="digest"),
                                          P("p1", R1, A, REC_A, runRaw="not a pin"), P("p1", R1, A, REC_A, extraKey=True),
                                          P("p1", R1, "a" * 201, REC_A), P("p1", R1, A, REC_A, sidecarId="other"), P("p1", R1 - 1, A, REC_A),
                                          {"op": "status"}]},
    {"id": "plan-roles", "steps": CHAIN + [P("p1", R1, A, CTX_A), P("p2", R1, A, REC_A, REC_A), P("p3", R1, A, "sidecar-4/variants/contract-recipe-a-edited.json"),
                                          P("p4", R1, A, REC_A, "sidecar-4/variants/run-recipe-a-wrong.json"),
                                          P("p5", R1, A, REC_A, subjectSet={"contractVersion": "2.12.0"}),
                                          E("conversion-plan-2.16.0/valid/g211-recipe-a.json", "e9", R1), {"op": "status"}]},
    {"id": "run-mismatch", "steps": CHAIN + [E(CTX_C, "e4", R1), E(REC_C, "e5", R1 + 1), E(RUN_C, "e6", R1 + 2),
                                            P("p1", R1 + 3, A, REC_A, RUN_C), P("p2", R1 + 3, "plans/count", REC_C, RUN_C), {"op": "status"}]},
    {"id": "stale-wire", "steps": CHAIN + [PA, P("p2", R1 + 1, B, REC_A), E(f"{SC23}/valid/good-count-1.json", "e4", R1 + 2, "sc23"), {"op": "status"},
                                          P("p3", R1 + 3, "plans/recipe-a-2", REC_A, RUN_A), P("p4", R1 + 4, A, REC_A, RUN_A), {"op": "status"}]},
    {"id": "stale-decision", "steps": CHAIN + [PA, P("p2", R1 + 1, B, REC_A), {"op": "decision", "document": "variants/decision-extra.json", "key": "d99",
                                                                              "expectedRevision": R1 + 2}, {"op": "status"}]},
    {"id": "interrupt-before-commit", "steps": CHAIN + [dict(PA, interrupt="before-commit"), {"op": "status"}, PA, {"op": "status"}]},
    {"id": "interrupt-after-commit", "steps": CHAIN + [dict(PA, interrupt="after-commit"), {"op": "status"}, PA, P("p2", R1 + 1, A, REC_A, RUN_A),
                                                     {"op": "status"}]},
    {"id": "tamper-plan", "steps": CHAIN + [PA, {"op": "tamper-editor", "index": 3}, {"op": "status"}, {"op": "backup", "expectedRevision": R1 + 1},
                                           {"op": "restore", "expectedRevision": R1 + 1, "backup": {"fromStep": len(CHAIN) + 3}}]},
    {"id": "tamper-subject", "steps": CHAIN + [PA, {"op": "tamper-editor", "index": 1}, {"op": "status"}, P("p2", R1 + 1, B, REC_A)]},
    {"id": "set-damaged", "steps": CHAIN + [PA, {"op": "tamper-set", "set": 0}, {"op": "status"}, P("p2", R1 + 1, B, REC_A)]},
    {"id": "tamper-wire", "steps": CHAIN + [PA, {"op": "tamper-wire", "index": 0}, {"op": "status"}, P("p2", R1 + 1, B, REC_A)]},
    {"id": "earlier-contract", "steps": [{"op": "start"}, {"op": "import", "key": "k1", "expectedRevision": 0, "set": "pio"},
                                         {"op": "decisions", "set": "pio", "expectedRevision": 1}, E(T_CTX, "e1", 10, "g23"), E(T_REC, "e2", 11),
                                         E(T_RUN, "e3", 12), P("p1", 13, "plans/temp", T_REC, T_RUN), P("p2", 14, "plans/temp-no-run", T_REC),
                                         {"op": "status"}]},
    {"id": "backup-restore", "steps": CHAIN + [PA, {"op": "backup", "expectedRevision": R1 + 1}, P("p2", R1 + 1, B, REC_A),
                                              {"op": "restore", "expectedRevision": R1 + 2, "backup": {"fromStep": len(CHAIN) + 1}}, {"op": "status"}]},
    {"id": "absent", "steps": [P("p1", 0, A, REC_A), {"op": "status"}]},
    {"id": "migrate-v3", "steps": [{"op": "create-v3"}, {"op": "migrate"}, P("p1", 2, A, REC_A), {"op": "status"}]},
]
HARNESS = dict(s4.HARNESS, **{
    "plan": "PUT /api/interpretations-plan; `subject` and `run` are fixture paths (or null) sent as the pin of that document "
            "({kind, contractVersion, id, version, digest}); `subjectSet` replaces values in the subject pin; `subjectDrop` removes that key "
            "from it; `runRaw` sends that value as `run`; `extraKey` adds the key \"note\": \"x\"; `sidecarId` replaces the sidecar id; "
            "`interrupt` makes the process stop at that point of the write (before-commit: after the rows are written, before the "
            "commit; after-commit: after the commit, before the reply), so no reply is observed",
    "decision": "PUT /api/interpretations-decision with the decision document at that path, about the snapshot of the set imported first",
})


def files():
    out = {rel: s4.dump(d) for rel, d in variants().items()}
    out["cases.json"] = s4.dump({"about": "Operation sequences for conversion plans in sidecar schema version 4 (RULES.md). Each case starts from a fresh, empty workspace database (workspace revision 0) with no sidecar. Paths are relative to fixtures/solution-intake/ unless they start with variants/ (this folder). Expected observations are in oracle.json.",
                                 "sets": s4.SETS, "decisions": s4.DECISIONS, "wire": s4.WIRE, "harness": HARNESS, "cases": CASES})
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
