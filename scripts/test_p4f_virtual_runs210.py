"""P4-F stage C (C2a): editor 2.10.0 virtual runs (fixtures/solution-intake/virtual-run-2.10.0/RULES.md).

Each stage-A generation contract in cases.json is run on the existing preview engine. The expected result of every case
comes from oracle.json, written from the rules, the wire documents and the published docs without reading the engine.
A matching case is a test result, not a generation result; a run clears no blocker of the contract's own check. Fixtures
are synthetic and imply no product support."""
import builtins, copy, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_virtual_runs_210 as v210, interpretation_intake as ii, preview
import generate_virtual_runs_210 as g

F = R/"fixtures/solution-intake/virtual-run-2.10.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["runs"]
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))["runs"]
CHECKS = json.loads((F/"checks.json").read_text(encoding="utf-8"))["checks"]
BY_RUN = {r["run"]: r for r in CASES}


def inputs(run): r = BY_RUN[run]; return g.contract(r["contract"]), g.wire(r["contract"])
def valid(run): return ii.load(F/"valid"/f"{run}.json")


def judge(doc, run):
    try: return v210.check(doc, *inputs(run))
    except ii.Violation as e: return {"code": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        for rel, text in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_text(encoding="utf-8"), text)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual({r["run"]: sorted(c["caseId"] for c in r["cases"]) for r in CASES}, {k: sorted(v) for k, v in ORACLE.items()})

    def test_each_valid_run_carries_the_oracle_expectations(self):
        for r in CASES:
            with self.subTest(r["run"]):
                self.assertEqual({c["caseId"]: c["expected"] for c in valid(r["run"])["body"]["cases"]}, ORACLE[r["run"]])


class Oracle(unittest.TestCase):
    def test_every_valid_run_passes_its_check(self):
        for r in CASES:
            with self.subTest(r["run"]): self.assertTrue(judge(valid(r["run"]), r["run"])["ok"])

    def test_the_runs_record_where_engine_and_oracle_disagree(self):
        # The oracle reads the 2.4.0 temp graph as a linear step from raw counts (unit 1) to Cel; the engine refuses a linear
        # step that changes the unit (graph.output-unit). That run is recorded as failed, not hidden; every other run passes.
        for r in CASES:
            got = valid(r["run"])["body"]; bad = sorted(c["caseId"] for c in got["cases"] if c["verdict"] == "mismatch")
            with self.subTest(r["run"]):
                if r["run"] == "g24-temp":
                    self.assertEqual((got["status"], bad), ("failed", ["raw-215", "raw-zero"]))
                    self.assertTrue(all(c["actual"] == {"outcome": "blocked", "codes": ["graph.output-unit", "mapping.input-invalid"]} for c in got["cases"]))
                else: self.assertEqual((got["status"], bad), ("passed-in-scope", []))

    def test_refused_documents_give_their_code(self):
        for x in CHECKS:
            with self.subTest(x["document"]): self.assertEqual(judge(ii.load(F/x["document"]), x["run"]), {"code": x["code"]})

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for x in CHECKS:
            with self.subTest(x["document"]), self.assertRaises(ii.Violation): v210.check(ii.load(F/x["document"]), *inputs(x["run"]))


class Boundaries(unittest.TestCase):
    def test_no_wire_or_intake_entry_takes_a_virtual_run(self):
        with self.assertRaises(ii.Violation) as e: ii.check(valid("g23-temp"))
        self.assertEqual(e.exception.code, "contract.kind-unknown")
        # interpretation_evidence.py carries a stored run as evidence of a 2.29.0 manifest (D1b); it never feeds
        # a run to a wire or intake check.
        for p in (R/"backend").glob("*.py"):
            if p.name not in ("interpretation_virtual_runs_210.py", "interpretation_virtual_runs_213.py", "interpretation_intake.py",
                              "interpretation_evidence.py"):
                with self.subTest(p.name): self.assertNotIn("virtual-run", p.read_text(encoding="utf-8"))

    def test_the_engine_is_called_as_it_is(self):
        # The recorded result is the engine's own result for the same state, mapping, samples and evaluation.
        c, w = inputs("g24-drop"); st, set_id, m = v210.state(c, w)
        for x in BY_RUN["g24-drop"]["cases"]:
            r = preview.run(copy.deepcopy(st), set_id, m["mappingId"], copy.deepcopy(x["samples"]), 1, copy.deepcopy(x["evaluation"]))
            got = v210.actual(c, w, x)
            with self.subTest(x["caseId"]):
                self.assertEqual(got["outcome"] == "value", r["result"] is not None)
                if r["result"] is not None: self.assertEqual((got["value"], got["type"], got["unit"]), (r["result"]["value"], r["result"]["valueType"], r["result"]["unit"]))
                else: self.assertEqual(got["codes"], sorted({i["code"] for i in r["issues"] if i["severity"] == "error"}))

    def test_only_error_issues_are_blocking_codes(self):
        # 300.3 is not exact in binary (a loss issue) and above the member's range (an error): only the error is a code.
        c, w = inputs("g23-temp")
        x = {"caseId": "inexact", "evaluation": g.EVAL, "samples": {"syn-l1-temp": g.t("300.3")}}
        self.assertEqual(v210.actual(c, w, x), {"outcome": "blocked", "codes": ["value.range"]})

    def test_a_matching_blocked_case_is_a_blocked_outcome(self):
        # A test that matches is not a generated value: blocked outcomes are counted apart from matches.
        s = valid("g23-temp")["body"]["summary"]
        self.assertEqual(s["matched"], s["cases"]); self.assertGreater(s["blockedOutcomes"], 0)
        self.assertEqual(s["valueOutcomes"] + s["blockedOutcomes"], s["cases"])

    def test_the_verdict_rules(self):
        val = {"outcome": "value", "value": "29.5", "type": "Double", "unit": {"status": "known", "code": "kPa"}, "quality": "uncertain"}
        exp = {"outcome": "value", "value": "29.50", "type": "Double", "unit": {"status": "known", "code": "kPa"}}
        self.assertEqual(v210.verdict(exp, val), "match")  # exact decimal; quality not compared
        self.assertEqual(v210.verdict(dict(exp, type="Decimal"), val), "mismatch")
        self.assertEqual(v210.verdict(dict(exp, unit={"status": "known", "code": "Pa"}), val), "mismatch")
        self.assertEqual(v210.verdict(dict(exp, value="29.51"), val), "mismatch")
        self.assertEqual(v210.verdict({"outcome": "blocked"}, val), "mismatch")
        blocked = {"outcome": "blocked", "codes": ["quality.bad-input", "time.stale-input"]}
        self.assertEqual(v210.verdict({"outcome": "blocked", "code": "time.stale-input"}, blocked), "match")
        self.assertEqual(v210.verdict({"outcome": "blocked", "code": "value.range"}, blocked), "mismatch")
        self.assertEqual(v210.verdict(exp, blocked), "mismatch")
        self.assertEqual(v210.verdict(dict(exp, value=True), dict(val, value=1)), "mismatch")

    def test_a_mismatch_fails_the_run(self):
        c, w = inputs("g23-temp"); r = BY_RUN["g23-temp"]
        wrong = dict(ORACLE["g23-temp"], normal={"outcome": "value", "value": "21.6", "type": "Double", "unit": {"status": "known", "code": "Cel"}})
        doc = v210.build("syn-v210.wrong", c, w, r["cases"], wrong)
        self.assertEqual((doc["body"]["status"], doc["body"]["summary"]["mismatched"]), ("failed", 1))
        self.assertEqual(v210.check(doc, c, w)["status"], "failed")

    def test_a_contract_changed_under_its_digest_is_refused(self):
        c, w = inputs("g23-temp"); changed = copy.deepcopy(c); changed["body"]["captureScope"] = "changed"
        with self.assertRaises(ii.Violation) as e: v210.check(valid("g23-temp"), changed, w)
        self.assertEqual(e.exception.code, "run.contract-mismatch")

    def test_wire_bytes_are_pinned(self):
        c, w = inputs("g24-drop"); doc = valid("g24-drop")
        key = next(k for k in w if k[0] == "value-graph")
        with self.assertRaises(ii.Violation) as e: v210.check(doc, c, {k: v for k, v in w.items() if k != key})
        self.assertEqual(e.exception.code, "pin.wire-missing")
        changed = dict(w); changed[key] = w[key] + b" "
        with self.assertRaises(ii.Violation) as e: v210.check(doc, c, changed)
        self.assertEqual(e.exception.code, "pin.wire-mismatch")

    def test_case_order_does_not_change_case_results(self):
        c, w = inputs("g23-temp"); r = BY_RUN["g23-temp"]
        a = v210.build("syn-v210.a", c, w, r["cases"], ORACLE["g23-temp"]); b = v210.build("syn-v210.a", c, w, r["cases"][::-1], ORACLE["g23-temp"])
        self.assertEqual({x["caseId"]: x for x in a["body"]["cases"]}, {x["caseId"]: x for x in b["body"]["cases"]})
        self.assertEqual(a["body"]["summary"], b["body"]["summary"])

    def test_checking_changes_no_input_and_reads_no_file(self):
        docs = {r["run"]: valid(r["run"]) for r in CASES}; ins = {r["run"]: inputs(r["run"]) for r in CASES}
        for k in docs: v210.check(docs[k], *ins[k])  # warm the schema registries
        before = copy.deepcopy((docs, ins))
        def refuse(*a, **k): raise AssertionError("file access during the check")
        with patch.object(builtins, "open", refuse):
            for k in docs: v210.check(docs[k], *ins[k])
        self.assertEqual((docs, ins), before)


if __name__ == "__main__": unittest.main()
