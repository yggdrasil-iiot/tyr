"""Synthetic cases for the interpretation chain report (P4-F stage C, C5a).

Written by Tyr: operation sequences over the merged fixtures and steps of sidecar-4 and sidecar-4-plans (sets,
decisions, contexts, contracts, runs, plans, the extra decision variant of sidecar-4-plans), each ending in chain
reports. No product file. `--check` fails when a generated file is out of date. Expected results live in oracle.json,
written separately.
"""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import generate_sidecar_4 as s4
import generate_sidecar_4_plans as s4p

OUT = R/"fixtures/solution-intake/chain-1"
CHAIN, BASE, E, P, PA = s4p.CHAIN, s4p.BASE, s4p.E, s4p.P, s4p.PA
R1, A, B = s4p.R1, s4p.A, s4p.B
REC_A = s4p.REC_A


def C(fmt, set_name="g211", **extra): return {"op": "chain", "set": set_name, "format": fmt, **extra}


PB = P("p2", R1 + 1, B, REC_A)
G27 = "generation-contract-2.7.0"
SETS = dict(s4.SETS, pio27=s4.SETS["pio"], kep27="synthetic-1.1.0/synthetic-kepware-like")
DECISIONS = dict(s4.DECISIONS, pio27=f"{G27}/decisions-pio.json", kep27=f"{G27}/decisions-kep.json")
WIRE = dict(s4.WIRE, g27=s4.wire_of(G27))
CONVERGE = [{"op": "start"}, {"op": "import", "key": "k1", "expectedRevision": 0, "set": "pio27"},
            {"op": "decisions", "set": "pio27", "expectedRevision": 1}, {"op": "import", "key": "k2", "expectedRevision": 7, "set": "kep27"},
            {"op": "decisions", "set": "kep27", "expectedRevision": 8, "keyPrefix": "dk"}, E(f"{G27}/contexts/speed.json", "e1", 13, "g27"),
            E(f"{G27}/valid/p-motor.json", "e2", 14), E(f"{G27}/valid/k-speed.json", "e3", 15)]
CASES = [
    {"id": "chain-candidate", "steps": CHAIN + [PA, PB, C("json"), C("html")]},
    {"id": "chain-stale", "steps": CHAIN + [PA, {"op": "decision", "document": "sidecar-4-plans/variants/decision-extra.json", "key": "d99",
                                                 "expectedRevision": R1 + 1}, C("json")]},
    {"id": "chain-two-contracts", "steps": CHAIN + [E(s4p.CTX_C, "e4", R1), E(s4p.REC_C, "e5", R1 + 1), E(s4p.RUN_C, "e6", R1 + 2),
                                                    P("p1", R1 + 3, "plans/count", s4p.REC_C, s4p.RUN_C), C("json"), C("html")]},
    {"id": "chain-earlier", "steps": [{"op": "start"}, {"op": "import", "key": "k1", "expectedRevision": 0, "set": "pio"},
                                      {"op": "decisions", "set": "pio", "expectedRevision": 1}, E(s4p.T_CTX, "e1", 10, "g23"), E(s4p.T_REC, "e2", 11),
                                      E(s4p.T_RUN, "e3", 12), P("p1", 13, "plans/temp", s4p.T_REC, s4p.T_RUN), C("json", "pio"), C("html", "pio")]},
    {"id": "chain-damaged-plan", "steps": CHAIN + [PA, {"op": "tamper-editor", "index": 3}, C("json"), C("html")]},
    {"id": "chain-damaged-contract", "steps": CHAIN + [PA, {"op": "tamper-editor", "index": 1}, C("json"), C("html")]},
    {"id": "chain-damaged-context", "steps": CHAIN + [PA, {"op": "tamper-editor", "index": 0}, C("json"), C("html")]},
    {"id": "chain-damaged-set", "steps": CHAIN + [PA, {"op": "tamper-set", "set": 0}, C("json")]},
    {"id": "chain-empty", "steps": BASE + [C("json"), C("html")]},
    {"id": "chain-other-set", "steps": CHAIN + [PA, {"op": "import", "key": "k2", "expectedRevision": R1 + 1, "set": "pio"},
                                                {"op": "decisions", "set": "pio", "expectedRevision": R1 + 2, "keyPrefix": "dp"},
                                                {"op": "tamper-editor", "index": 3}, C("json", "pio"), C("json")]},
    {"id": "chain-converge", "steps": CONVERGE + [C("json", "pio27"), C("json", "kep27"), C("html", "kep27")]},
    {"id": "chain-refusals", "steps": [C("json"), {"op": "start"}, C("json"), {"op": "import", "key": "k1", "expectedRevision": 0, "set": "g211"},
                                       C("pdf"), C("json", extraKey=True), C("json", "pio"), C("json", digestRaw=7)]},
    {"id": "chain-read-only", "steps": CHAIN + [PA, {"op": "status"}, C("json"), C("html"), C("xlsx"), {"op": "status"}]},
]
HARNESS = dict(s4p.HARNESS, **{
    "chain": "PUT /api/interpretations-chain with {\"snapshotDigest\": the snapshot digest of SETS[set], \"format\": format}; `extraKey` adds "
             "the key \"note\": \"x\"; `digestRaw` sends that value as snapshotDigest. Observed: http, code, fileName; for json the parsed "
             "report with the digest of every conversion plan pin replaced by \"<plan>\"; for html the three paragraphs before the tables "
             "with the JSON sha256 replaced by \"<sha256>\", and each section's table as rows of cell texts (header row first); for xlsx "
             "only the sheet names",
    "decision": s4p.HARNESS["decision"],
    "decisions (keyPrefix)": "a decisions step with keyPrefix sends the idempotency keys <keyPrefix>0, <keyPrefix>1, ... instead of d0, d1, ...",
})


def files():
    return {"cases.json": s4.dump({"about": "Operation sequences for the interpretation chain report (RULES.md). Each case starts from a fresh, empty workspace database (workspace revision 0) with no sidecar. Paths are relative to fixtures/solution-intake/. Expected observations are in oracle.json.",
                                   "sets": SETS, "decisions": DECISIONS, "wire": WIRE, "harness": HARNESS, "cases": CASES})}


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
