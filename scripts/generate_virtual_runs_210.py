"""Synthetic fixtures for editor 2.10.0 virtual runs (P4-F stage C, C2a).

Written by Tyr: the cases (inputs only) for valid stage-A generation contracts, then, once oracle.json exists, one virtual
run per contract built from the cases, the oracle's expected results and the existing preview engine, plus refused
variants with one violation each. `--check` fails when a generated file is out of date.
"""
import copy, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_virtual_runs_210 as v210

OUT = R/"fixtures/solution-intake/virtual-run-2.10.0"
FIX = R/"fixtures/solution-intake"
AT = "2026-12-18T00:00:01.000Z"; OBS = "2026-12-18T00:00:00.500Z"; OTHER = "2026-12-18T00:00:00.700Z"; STALE = "2026-12-17T23:59:55.000Z"
EVAL = {"at": AT, "triggerSequence": None}


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def t(v, quality="good", at=OBS): return {"value": {"typedValue": v}, "quality": quality, "sourceTimestamp": at, "serverTimestamp": at, "sequence": None}
def case(cid, samples, evaluation=EVAL): return {"caseId": cid, "evaluation": evaluation, "samples": samples}
def drop(prefix, a, b, **kw): return case(prefix, {"syn-c-press-in": t(a, **kw), "syn-c-press-out": t(b)})


RUNS = [
    {"run": "g23-temp", "contract": "generation-contract-2.3.0/valid/temp.json", "cases": [
        case("normal", {"syn-l1-temp": t("21.5")}), case("negative", {"syn-l1-temp": t("-3.25")}),
        case("out-of-range", {"syn-l1-temp": t("1234")}), case("bad-quality", {"syn-l1-temp": t("21.5", quality="bad")}),
        case("stale", {"syn-l1-temp": t("21.5", at=STALE)}), case("boolean-value", {"syn-l1-temp": t(True)})]},
    {"run": "g23-speed", "contract": "generation-contract-2.3.0/valid/speed.json", "cases": [
        case("normal", {"syn-l1-speed": {"typedValue": "1450.5"}}, None), case("negative", {"syn-l1-speed": {"typedValue": "-1"}}, None),
        case("text-value", {"syn-l1-speed": {"typedValue": "fast"}}, None)]},
    {"run": "g23-mode", "contract": "generation-contract-2.3.0/valid/mode.json", "cases": [
        case("zero", {"syn-l1-mode": t(0)}), case("two", {"syn-l1-mode": t(2)}), case("large", {"syn-l1-mode": t(1234)}),
        case("minus-one", {"syn-l1-mode": t(-1)})]},
    {"run": "g24-drop", "contract": "generation-contract-2.4.0/valid/drop.json", "cases": [
        drop("normal", "350.0", "320.5"), drop("equal", "101.3", "101.3"), drop("reversed", "300", "320.5"),
        case("skew", {"syn-c-press-in": t("350.0"), "syn-c-press-out": t("320.5", at=OTHER)}),
        case("one-missing", {"syn-c-press-in": t("350.0")})]},
    {"run": "g24-temp", "contract": "generation-contract-2.4.0/valid/temp.json", "cases": [
        case("raw-215", {"syn-c-temp-raw": t(215)}), case("raw-zero", {"syn-c-temp-raw": t(0)})]},
    {"run": "g25-temp", "contract": "generation-contract-2.5.0/valid/temp.json", "cases": [
        case("normal", {"syn-c-temp": t("21.5")}), case("uncertain", {"syn-c-temp": t("21.5", quality="uncertain")})]},
    {"run": "g25-drop", "contract": "generation-contract-2.5.0/valid/drop.json", "cases": [
        drop("normal", "350.0", "320.5"), drop("bad-in", "350.0", "320.5", quality="bad")]},
    {"run": "g27-p-temp", "contract": "generation-contract-2.7.0/valid/p-temp.json", "cases": [
        case("normal", {"syn-p-temp": t("21.5")})]},
    {"run": "g27-y-count", "contract": "generation-contract-2.7.0/valid/y-count.json", "cases": [
        case("count", {"syn-y-count-raw": t(1234)}), case("int32-max", {"syn-y-count-raw": t(2147483647)}),
        case("negative", {"syn-y-count-raw": t(-5)})]},
    {"run": "g27-k-speed", "contract": "generation-contract-2.7.0/valid/k-speed.json", "cases": [
        case("normal", {"syn-k-speed": t("1450")})]},
    {"run": "g27-x-temp-int", "contract": "generation-contract-2.7.0/valid/x-temp-int.json", "cases": [
        case("raw-215", {"syn-x-temp-raw": t(215)})]},
]


def wire(contract_path):
    folder = (FIX/contract_path).parents[1]
    return {(e["kind"], e["id"], e["version"]): (folder/"wire"/e["file"]).read_bytes() for e in json.loads((folder/"wire/manifest.json").read_text(encoding="utf-8"))}


def contract(path): return ii.load(FIX/path)


def runs(oracle):
    out = {}
    for r in RUNS:
        expected = oracle["runs"][r["run"]]
        out[r["run"]] = v210.build("syn-v210." + r["run"], contract(r["contract"]), wire(r["contract"]), r["cases"], expected)
    return out


def variant(base, change, restamp=True):
    d = copy.deepcopy(base); change(d)
    return stamp(d) if restamp else d


def refused(valid):
    base = valid["g23-temp"]; b = lambda d: d["body"]; c0 = lambda d: d["body"]["cases"][0]
    return {
        "kind-unknown": ("g23-temp", "contract.kind-unknown", variant(base, lambda d: d.__setitem__("kind", "record-context"))),
        "version-unsupported": ("g23-temp", "contract.version-unsupported", variant(base, lambda d: d.__setitem__("contractVersion", "2.9.0"), restamp=False)),
        "non-integer-number": ("g23-temp", "jcs.non-integer-number", variant(base, lambda d: b(d)["summary"].__setitem__("cases", 6.5), restamp=False)),
        "digest-mismatch": ("g23-temp", "digest.mismatch", variant(base, lambda d: b(d).__setitem__("status", "failed"), restamp=False)),
        "record-mapping-run": ("g23-temp", "contract.schema", variant(base, lambda d: b(d)["contract"].__setitem__("contractVersion", "2.6.0"))),
        "not-covered-trimmed": ("g23-temp", "contract.schema", variant(base, lambda d: b(d).__setitem__("notCovered", ["inputs-outside-cases"]))),
        "contract-other": ("g23-temp", "run.contract-mismatch", variant(base, lambda d: b(d).__setitem__("contract", valid["g23-speed"]["body"]["contract"]))),
        "case-duplicate": ("g23-temp", "run.case-duplicate", variant(base, lambda d: b(d)["cases"][1].__setitem__("caseId", "normal"))),
        "actual-tampered": ("g23-temp", "run.actual-mismatch", variant(base, lambda d: c0(d)["actual"].__setitem__("value", "21.6"))),
        "samples-changed": ("g23-temp", "run.actual-mismatch", variant(base, lambda d: c0(d)["samples"]["syn-l1-temp"]["value"].__setitem__("typedValue", "22.5"))),
        "verdict-tampered": ("g23-temp", "run.verdict-mismatch", variant(base, lambda d: c0(d)["expected"].__setitem__("value", "99"))),
        "summary-tampered": ("g23-temp", "run.summary-mismatch", variant(base, lambda d: b(d)["summary"].__setitem__("valueOutcomes", b(d)["summary"]["valueOutcomes"] + 1))),
        "status-tampered": ("g23-temp", "run.status-mismatch", variant(base, lambda d: b(d).__setitem__("status", "failed" if b(d)["status"] == "passed-in-scope" else "passed-in-scope"))),
    }


def files():
    out = {"cases.json": dump({"about": "Cases (inputs only) for editor 2.10.0 virtual runs; expected results are in oracle.json.", "runs": RUNS})}
    o = OUT/"oracle.json"
    if not o.is_file(): return out
    valid = runs(json.loads(o.read_text(encoding="utf-8")))
    out.update({"valid/" + k + ".json": dump(v) for k, v in valid.items()})
    bad = refused(valid)
    out.update({"refused/" + k + ".json": dump(d) for k, (_, _, d) in bad.items()})
    out["refused/not-an-object.json"] = dump([])
    checks = [{"document": f"refused/{k}.json", "run": r, "code": code} for k, (r, code, _) in sorted(bad.items())]
    checks.append({"document": "refused/not-an-object.json", "run": "g23-temp", "code": "contract.not-an-object"})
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
