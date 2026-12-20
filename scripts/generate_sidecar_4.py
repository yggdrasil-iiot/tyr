"""Synthetic cases for the sidecar schema version 4 (P4-F stage C, C4b-1): editor and wire documents in the sidecar.

Written by Tyr: operation sequences over merged fixtures (the 2.11.0 and 2.3.0 generation contract sets, their
decisions, contexts, contracts and wire documents, the 2.13.0 and 2.10.0 virtual runs, the 2.3.0 semantic context
chain) and a few variants built here (a wire document with another body under the same key, a wire entry without a
kind, a contract with an edited reason under the same id and version, a run whose first expected value is wrong). No
product file. `--check` fails when a generated file is out of date. Expected results live in oracle.json, written
separately.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/sidecar-4"
SRC = R/"fixtures/solution-intake"
G211, G23, SC23 = "generation-contract-2.11.0", "generation-contract-2.3.0", "semantic-context-2.3.0"


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def load(p): return json.loads((SRC/p).read_text(encoding="utf-8"))
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc


def wire_of(folder):
    """Paths of every wire document of a fixture folder, in manifest order."""
    return [f"{folder}/wire/{e['file']}" for e in json.loads((SRC/folder/"wire/manifest.json").read_text(encoding="utf-8"))]


def variants():
    first = wire_of(G211)[0]; w = load(first)
    other = copy.deepcopy(w); other.setdefault("description", ""); other["description"] = str(other.get("description")) + " (another body)"
    contract = load(f"{G211}/valid/recipe-a.json"); contract["body"]["claimAccounts"][0]["reason"] += " (edited)"; stamp(contract)
    run = load("virtual-run-2.13.0/valid/g211-recipe-a.json"); run["body"]["cases"][0]["expected"]["value"] = "0"; stamp(run)
    return {"variants/wire-other-body.json": other, "variants/wire-no-kind.json": {"id": "synthetic/c4b1/no-kind", "version": "1.0.0"},
            "variants/contract-recipe-a-edited.json": contract, "variants/run-recipe-a-wrong.json": run}


SETS = {"g211": f"{G211}/set", "pio": "synthetic-1.1.0/synthetic-pio-like"}
DECISIONS = {"g211": f"{G211}/decisions.json", "pio": f"{G23}/decisions.json"}
WIRE = {"g211": wire_of(G211), "g23": wire_of(G23), "sc23": wire_of(SC23)}


def E(doc, key, rev, wire=None, **extra): return {"op": "editor", "key": key, "expectedRevision": rev, "document": doc, "wire": wire or [], **extra}


CTX_A, REC_A, RUN_A = f"{G211}/contexts/a.json", f"{G211}/valid/recipe-a.json", "virtual-run-2.13.0/valid/g211-recipe-a.json"
BASE = [{"op": "start"}, {"op": "import", "key": "k1", "expectedRevision": 0, "set": "g211"}, {"op": "decisions", "set": "g211", "expectedRevision": 1}]
R0 = 35  # revision after BASE: 1 import + 34 decisions
CHAIN = BASE + [E(CTX_A, "e1", R0, "g211"), E(REC_A, "e2", R0 + 1), E(RUN_A, "e3", R0 + 2)]
CASES = [
    {"id": "store-chain", "steps": CHAIN + [{"op": "status"}]},
    {"id": "store-again", "steps": CHAIN + [E(REC_A, "e4", R0 + 3), E(REC_A, "e4", R0 + 3), E(RUN_A, "e4", R0 + 3), {"op": "status"},
                                            E(REC_A, "e4", R0 + 3, [WIRE["g211"][0]])]},
    {"id": "absent", "steps": [E(CTX_A, "e1", 0, "g211"), {"op": "status"}]},
    {"id": "request-shape", "steps": BASE + [E(CTX_A, "e1", R0, "g211", wireNotList=True), E(CTX_A, "e1", R0, "g211", sidecarId="other"),
                                            E(CTX_A, "e1", R0 - 1, "g211"), {"op": "status"}]},
    {"id": "wire-refusals", "steps": BASE + [E(CTX_A, "e1", R0, ["variants/wire-no-kind.json"]), E(CTX_A, "e2", R0, ["raw:not json"]),
                                            E(CTX_A, "e3", R0, [WIRE["g211"][0], "variants/wire-other-body.json"]), E(CTX_A, "e4", R0, "g211"),
                                            E(REC_A, "e5", R0 + 1, ["variants/wire-other-body.json"]), {"op": "status"}]},
    {"id": "document-refusals", "steps": BASE + [E(f"{SETS['g211']}/interpretation-snapshot.json", "e1", R0), E("raw:not json", "e2", R0),
                                                E("condition-rule-2.8.0/valid/op-state-eager.json", "e3", R0), E(REC_A, "e4", R0, "g211"),
                                                E(CTX_A, "e5", R0, "g211"), E(RUN_A, "e6", R0 + 1), E(REC_A, "e7", R0 + 1),
                                                E("variants/contract-recipe-a-edited.json", "e8", R0 + 2), E("variants/run-recipe-a-wrong.json", "e9", R0 + 2),
                                                {"op": "status"}]},
    {"id": "set-unknown", "steps": [{"op": "start"}, E(CTX_A, "e1", 0, "g211"), E(REC_A, "e2", 1), {"op": "status"}]},
    {"id": "set-damaged", "steps": BASE + [E(CTX_A, "e1", R0, "g211"), {"op": "tamper-set", "set": 0}, E(REC_A, "e2", R0 + 1), {"op": "status"}]},
    {"id": "context-chain", "steps": [{"op": "start"}, E(f"{SC23}/valid/good-count-2.json", "e1", 0, "sc23"), E(f"{SC23}/valid/good-count-1.json", "e2", 0, "sc23"),
                                      E(f"{SC23}/valid/good-count-3.json", "e3", 1), E(f"{SC23}/valid/good-count-2.json", "e4", 1),
                                      E(f"{SC23}/valid/good-count-3.json", "e5", 2), E(f"{SC23}/refused/meaning-changed-same-uri.json", "e6", 3), {"op": "status"}]},
    {"id": "earlier-contract", "steps": [{"op": "start"}, {"op": "import", "key": "k1", "expectedRevision": 0, "set": "pio"},
                                         {"op": "decisions", "set": "pio", "expectedRevision": 1}, E(f"{G23}/contexts/temp.json", "e1", 10, "g23"),
                                         E(f"{G23}/valid/temp.json", "e2", 11), E("virtual-run-2.10.0/valid/g23-temp.json", "e3", 12), {"op": "status"}]},
    {"id": "tamper-wire", "steps": CHAIN + [{"op": "tamper-wire", "index": 0}, {"op": "status"}, {"op": "backup", "expectedRevision": R0 + 3},
                                           {"op": "restore", "expectedRevision": R0 + 3, "backup": {"fromStep": len(CHAIN) + 2}}]},
    {"id": "tamper-editor", "steps": CHAIN + [{"op": "tamper-editor", "index": 1}, {"op": "status"}]},
    {"id": "backup-restore", "steps": CHAIN + [{"op": "backup", "expectedRevision": R0 + 3}, E(f"{G211}/contexts/b.json", "e4", R0 + 3),
                                               {"op": "restore", "expectedRevision": R0 + 4, "backup": {"fromStep": len(CHAIN)}}, {"op": "status"}]},
    {"id": "migrate-v3", "steps": [{"op": "create-v3"}, {"op": "status"}, {"op": "migrate"}, {"op": "status"}, E(CTX_A, "e1", 2, "g211"),
                                   {"op": "restore", "expectedRevision": 3, "backup": {"prefix": "v3-"}}]},
    {"id": "migrate-v1", "steps": [{"op": "create-v1"}, {"op": "migrate"}, {"op": "status"}]},
    {"id": "wire-limits", "steps": BASE + [E(CTX_A, "e1", R0, "g211", wireObject=True), E(CTX_A, "e2", R0, [WIRE["g211"][0]] * 33),
                                          E(CTX_A, "e3", R0, WIRE["g211"] + [WIRE["g211"][0]] * 15), {"op": "status"}]},
    {"id": "own-check-refusals", "steps": BASE + [E(f"{SC23}/refused/code-duplicate.json", "e1", R0, "sc23"), E(CTX_A, "e2", R0, "g211"),
                                                 E(f"{G211}/refused/recipe-a-reads-plc.json", "e3", R0 + 1), {"op": "status"}]},
    {"id": "set-damaged-after", "steps": CHAIN + [{"op": "tamper-set", "set": 0}, {"op": "status"}]},
    {"id": "newer", "steps": [{"op": "start"}, {"op": "set-schema-version", "value": 5}, {"op": "status"}, E(CTX_A, "e1", 0, "g211"), {"op": "migrate"}]},
]
HARNESS = {
    "start": "PUT /api/interpretations-start with {}",
    "status": "GET /api/interpretations",
    "import": "PUT /api/interpretations-import with the three files of SETS[set]",
    "decisions": "PUT /api/interpretations-decision once for each decision of DECISIONS[set], in file order, with expectedRevision counting up from the step's value and keys d0, d1, ...; observed as the last reply",
    "editor": "PUT /api/interpretations-editor; `document` and each `wire` entry are fixture paths (or `raw:<text>` for those bytes); `wire` given as a set name means every wire document of WIRE[name]; `wireNotList` sends `wire` as a string; `wireObject` sends `wire` as an empty object {}; `sidecarId` replaces the sidecar id",
    "tamper-set": "flip one byte near the end of the snapshot bytes of the set at that position (as in sidecar-2)",
    "tamper-wire": "flip one byte near the end of the stored bytes of the wire document at that position (kind, id, version order)",
    "tamper-editor": "flip one byte near the end of the stored bytes of the editor document at that position (storing order)",
    "backup": "PUT /api/interpretations-backup",
    "restore": "PUT /api/interpretations-restore; `backup` names the backup made at step `fromStep`, or the one whose name starts with `prefix`",
    "create-v3": "write a schema version 3 sidecar holding the g211 set, as Tyr wrote them before C4b-1",
    "create-v1": "write a schema version 1 sidecar holding the g211 set",
    "migrate": "PUT /api/interpretations-migrate with {}",
    "set-schema-version": "rewrite the schema version recorded inside the sidecar to value",
}


def files():
    out = {rel: dump(d) for rel, d in variants().items()}
    out["cases.json"] = dump({"about": "Operation sequences for sidecar schema version 4 (RULES.md). Each case starts from a fresh, empty workspace database (workspace revision 0) with no sidecar. Paths are relative to fixtures/solution-intake/ unless they start with variants/ (this folder). Expected observations are in oracle.json.",
                              "sets": SETS, "decisions": DECISIONS, "wire": WIRE, "harness": HARNESS, "cases": CASES})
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
