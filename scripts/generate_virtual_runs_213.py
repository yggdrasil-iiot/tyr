"""Synthetic fixtures for editor 2.13.0 virtual runs (P4-F C2b-3).

Written by Tyr. Three more 2.11.0 generation contracts on the 2.11.0 snapshot set, whose members are Int32 so that the
engine's cast can overflow or round (contracts/, wire/, contexts/, decisions.json); the cases (inputs only) for valid
2.11.0 and 2.12.0 contracts; then, once oracle.json exists, one virtual run per entry built from the cases, the oracle's
expected results and the existing preview engine, plus refused variants with one violation each. `--check` fails when a
generated file is out of date.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_virtual_runs_213 as v213
import generate_generation_contracts_211 as g

OUT = R/"fixtures/solution-intake/virtual-run-2.13.0"
FIX = R/"fixtures/solution-intake"
AT = "2026-12-19T00:00:01.000Z"; OBS = "2026-12-19T00:00:00.500Z"
EVAL = {"at": AT, "triggerSequence": None}
CAST_I = lambda rounding: {"op": "cast", "to": "Int32", "overflow": "error", "rounding": rounding}


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc


# ---- three 2.11.0 contracts with Int32 members ----
def int_leaf(mid, unit="1"): return dict(g.leaf(mid, unit), valueType="Int32")


SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-v213-press", "version": "1.0.0",
            "members": [int_leaf("count"), int_leaf("temp", "Cel"), int_leaf("temp-exact", "Cel")]}
TARGET = dict(g.TARGET, id="syn-v213-press2", label="Synthetic press 2 (Int32 members for virtual runs)", semanticDefinitionRef={"id": SEMANTIC["id"], "version": "1.0.0"})
P_EXACT = [{"kind": "member", "memberId": "temp-exact"}]


def mapping(mid, value, path, unit, rounding):
    return dict(g.mapping(mid, value, path, unit), transform=[CAST_I(rounding)])


MAPPING_SET = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-v213-mapping", "version": "1.0.0", "equipmentInstanceId": g.EQ,
               "targetInstanceRef": {"id": TARGET["id"], "version": "1.0.0"}, "mappings": [
                   mapping("count", g.gval("count", "count"), g.P_COUNT, "1", "half-even"), mapping("temp", g.gval("temp", "temp"), g.P_TEMP, "Cel", "half-even"),
                   mapping("temp-exact", g.gval("temp", "temp"), P_EXACT, "Cel", "exact")]}
WIRE = {"semantic.json": SEMANTIC, "target.json": TARGET, "mapping-set.json": MAPPING_SET,
        **{f"source-{k}.json": g.SOURCES[k] for k in ("low", "high", "temp")}, **{f"graph-{k}.json": g.GRAPHS[k] for k in ("count", "temp")}}
REASONS = {"count-facts": "Press2.Count is read as Int32 without a unit.", "temp-facts": "Press2.Temp is read as Int32, in whole degrees."}


def decisions(snapshot):
    out, previous = {}, None
    for i, (name, kind, tid, reason) in enumerate(g.DECISIONS):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/v213/decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": g.ref(snapshot), "target": {"type": kind, "id": tid}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-c", "reason": REASONS.get(name, reason), "decidedAt": f"2026-12-19T13:00:{i:02d}Z",
                            "previousDecisionDigest": previous, "evidenceRefs": ["synthetic press 2 notes"]}})
        out[name] = d; previous = d["digest"]
    return out


def int_contracts():
    """count-int, temp-int and temp-int-exact: the 2.11.0 count and temp-scaled contracts with Int32 members."""
    docs = g.snapshot_set(); D = decisions(docs["interpretation-snapshot.json"])
    saved = {k: getattr(g, k) for k in ("SEMANTIC", "TARGET", "MAPPING_SET", "CONTEXTS")}
    try:
        g.SEMANTIC, g.TARGET, g.MAPPING_SET = SEMANTIC, TARGET, MAPPING_SET
        g.CONTEXTS = {**saved["CONTEXTS"], "count": g.context("count", g.P_COUNT, "Parts pressed since the counter was last reset."),
                      "temp": g.context("temp", g.P_TEMP, "Press temperature in whole degrees."),
                      "temp-exact": g.context("temp-exact", P_EXACT, "Press temperature in whole degrees, taken only when exact.")}
        contexts = {k: g.CONTEXTS[k] for k in ("count", "temp", "temp-exact")}
        for c in contexts.values(): c["id"] = c["id"].replace("/g211/", "/v213/"); stamp(c)
        base = g.contracts(docs, D)  # the other contracts it builds are not used
    finally:
        for k, v in saved.items(): setattr(g, k, v)
    out = {}
    for name, src, ctx in (("count-int", "count", "count"), ("temp-int", "temp-scaled", "temp"), ("temp-int-exact", "temp-scaled", "temp-exact")):
        d = copy.deepcopy(base[src]); b = d["body"]
        d["id"] = f"synthetic/v213/contract-{name}"
        b["semanticContextRef"] = dict(g.ref(contexts[ctx]), contractVersion="2.3.0")
        b["assembly"].update(mappingId=ctx, memberPath=contexts[ctx]["body"]["memberPath"])
        for f in b["valueFacts"]:
            if f["target"]["kind"] == "output" and f["field"] == "valueType": f["wireValue"] = "Int32"
        out[name] = stamp(d)
    return docs, D, contexts, out


# ---- cases ----
def t(hexbytes, quality="good"): return {"value": {"bytesHex": hexbytes}, "quality": quality, "sourceTimestamp": OBS, "serverTimestamp": OBS, "sequence": None}
def case(cid, samples): return {"caseId": cid, "evaluation": EVAL, "samples": samples}
def words(cid, low, high, **kw): return case(cid, {"syn-g211-low": t(low), "syn-g211-high": t(high, **kw)})
def temp(cid, raw): return case(cid, {"syn-g211-temp": t(raw)})
def pick(cid, idx): return case(cid, {"syn-g212-idx": t(idx), "syn-g212-c0": t("6400"), "syn-g212-c1": t("c800"), "syn-g212-c2": t("2c01")})


G211, G212, V = "generation-contract-2.11.0/valid", "generation-contract-2.12.0/valid", "virtual-run-2.13.0/contracts"
RUNS = [
    {"run": "g211-count", "contract": f"{G211}/count.json", "cases": [
        words("normal", "3412", "0100"), words("zero", "0000", "0000"), words("max", "ffff", "ffff"), words("high-bad", "3412", "0100", quality="bad"),
        case("high-missing", {"syn-g211-low": t("3412")})]},
    {"run": "g211-slot-2", "contract": f"{G211}/slot-2.json", "cases": [
        case("normal", {"syn-g211-arr": t("0a00 1400 1e00 2800")}), case("max", {"syn-g211-arr": t("0000 ffff 0000 0000")})]},
    {"run": "g211-recipe-a", "contract": f"{G211}/recipe-a.json", "cases": [
        case("min", {"syn-g211-a": t("0080")}), case("max", {"syn-g211-a": t("ff7f")})]},
    {"run": "g211-temp-scaled", "contract": f"{G211}/temp-scaled.json", "cases": [
        temp("normal", "d700"), temp("tenths", "0300"), temp("min", "0080")]},
    {"run": "v213-count-int", "contract": f"{V}/count-int.json", "cases": [
        words("normal", "3412", "0100"), words("int32-max", "ffff", "ff7f"), words("int32-max-plus-one", "0000", "0080"), words("max", "ffff", "ffff")]},
    {"run": "v213-temp-int", "contract": f"{V}/temp-int.json", "cases": [
        temp("whole", "dc00"), temp("half-even-down", "e100"), temp("half-even-up", "d700"), temp("negative-half", "f1ff")]},
    {"run": "v213-temp-int-exact", "contract": f"{V}/temp-int-exact.json", "cases": [temp("whole", "dc00"), temp("half", "d700")]},
    {"run": "g212-select", "contract": f"{G212}/select.json", "cases": [
        pick("first", "0000"), pick("last", "0200"), pick("past-last", "0300"), pick("negative", "ffff")]},
    {"run": "g212-select-default", "contract": f"{G212}/select-default.json", "cases": [
        pick("last", "0200"), pick("past-last", "0300"), pick("negative", "ffff")]},
]


def wire(contract_path):
    folder = (FIX/contract_path).parents[1]
    return {(e["kind"], e["id"], e["version"]): (folder/"wire"/e["file"]).read_bytes() for e in json.loads((folder/"wire/manifest.json").read_text(encoding="utf-8"))}


def contract(path): return ii.load(FIX/path)


def runs(oracle):
    return {r["run"]: v213.build("syn-v213." + r["run"], contract(r["contract"]), wire(r["contract"]), r["cases"], oracle["runs"][r["run"]]) for r in RUNS}


def variant(base, change, restamp=True):
    d = copy.deepcopy(base); change(d)
    return stamp(d) if restamp else d


def refused(valid):
    base = valid["v213-temp-int"]; b = lambda d: d["body"]; c = lambda d, i: d["body"]["cases"][i]
    blocked = valid["v213-count-int"]
    return {
        "version-unsupported": ("v213-temp-int", "contract.version-unsupported", variant(base, lambda d: d.__setitem__("contractVersion", "2.10.0"), restamp=False)),
        "earlier-contract": ("v213-temp-int", "contract.schema", variant(base, lambda d: b(d)["contract"].__setitem__("contractVersion", "2.7.0"))),
        "not-covered-trimmed": ("v213-temp-int", "contract.schema", variant(base, lambda d: b(d).__setitem__("notCovered", list(v213.NOT_COVERED[:3])))),
        "expected-without-losses": ("v213-temp-int", "contract.schema", variant(base, lambda d: c(d, 0)["expected"].pop("losses"))),
        "expected-blocked-without-codes": ("v213-count-int", "contract.schema", variant(blocked, lambda d: c(d, 2)["expected"].pop("codes"))),
        "contract-other": ("v213-temp-int", "run.contract-mismatch", variant(base, lambda d: b(d).__setitem__("contract", valid["v213-temp-int-exact"]["body"]["contract"]))),
        "case-duplicate": ("v213-temp-int", "run.case-duplicate", variant(base, lambda d: c(d, 1).__setitem__("caseId", "whole"))),
        "losses-tampered": ("v213-temp-int", "run.actual-mismatch", variant(base, lambda d: c(d, 2)["actual"].__setitem__("losses", []))),
        "selection-tampered": ("g212-select", "run.actual-mismatch", variant(valid["g212-select"], lambda d: c(d, 0)["actual"]["selections"][0].__setitem__("selectedIndex", 1))),
        "codes-tampered": ("v213-count-int", "run.actual-mismatch", variant(blocked, lambda d: c(d, 2)["actual"].__setitem__("codes", ["mapping.input-invalid", "value.overflow"]))),
        "verdict-losses": ("v213-temp-int", "run.verdict-mismatch", variant(base, lambda d: c(d, 2)["expected"].__setitem__("losses", []))),
        "verdict-codes": ("v213-count-int", "run.verdict-mismatch", variant(blocked, lambda d: c(d, 2)["expected"].__setitem__("codes", ["mapping.input-invalid", "value.overflow"]))),
        "summary-lossy": ("v213-temp-int", "run.summary-mismatch", variant(base, lambda d: b(d)["summary"].__setitem__("lossyOutcomes", 0))),
        "status-tampered": ("v213-temp-int", "run.status-mismatch", variant(base, lambda d: b(d).__setitem__("status", "failed"))),
    }


def files():
    docs, D, contexts, extra = int_contracts()
    out = {"decisions.json": dump(list(D.values())), **{f"contexts/{k}.json": dump(v) for k, v in contexts.items()},
           **{f"contracts/{k}.json": dump(v) for k, v in extra.items()}, **{f"wire/{k}": dump(v) for k, v in WIRE.items()}}
    out["wire/manifest.json"] = dump([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    out["cases.json"] = dump({"about": "Cases (inputs only) for editor 2.13.0 virtual runs; expected results are in oracle.json. Contracts under "
                              "virtual-run-2.13.0/contracts are checked with the 2.11.0 snapshot set and this folder's decisions.json and contexts/.", "runs": RUNS})
    o = OUT/"oracle.json"
    if not o.is_file(): return out
    valid = runs(json.loads(o.read_text(encoding="utf-8")))
    out.update({"valid/" + k + ".json": dump(v) for k, v in valid.items()})
    bad = refused(valid)
    out.update({"refused/" + k + ".json": dump(d) for k, (_, _, d) in bad.items()})
    checks = [{"document": f"refused/{k}.json", "run": r, "code": code} for k, (r, code, _) in sorted(bad.items())]
    out["checks.json"] = dump({"about": "Refused virtual runs, the run each was made from, and the code of its single violation.", "checks": checks})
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
    print("ok")
