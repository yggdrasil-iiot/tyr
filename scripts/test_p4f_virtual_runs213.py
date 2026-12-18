"""P4-F C2b-3: editor 2.13.0 virtual runs (fixtures/solution-intake/virtual-run-2.13.0/RULES.md).

Each 2.11.0 and 2.12.0 generation contract in cases.json is run on the existing preview engine. The expected result of
every case, with its exact error codes, losses and selections, comes from oracle.json, written from the rules, the wire
documents and the published docs without reading the engine. A matching case is a test result, not a generation result;
a run clears no blocker of the contract's own check. Fixtures are synthetic and imply no product support."""
import builtins, copy, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_virtual_runs_213 as v213, interpretation_virtual_runs_210 as v210, interpretation_contracts_211 as c211
import interpretation_intake as ii, preview
import generate_virtual_runs_213 as g

F = R/"fixtures/solution-intake/virtual-run-2.13.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["runs"]
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))["runs"]
CHECKS = json.loads((F/"checks.json").read_text(encoding="utf-8"))["checks"]
BY_RUN = {r["run"]: r for r in CASES}
G211 = R/"fixtures/solution-intake/generation-contract-2.11.0"


def inputs(run): r = BY_RUN[run]; return g.contract(r["contract"]), g.wire(r["contract"])
def valid(run): return ii.load(F/"valid"/f"{run}.json")
def case(run, cid): return next(c for c in valid(run)["body"]["cases"] if c["caseId"] == cid)


def judge(doc, run):
    try: return v213.check(doc, *inputs(run))
    except ii.Violation as e: return {"code": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        for rel, text in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_text(encoding="utf-8"), text)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual({r["run"]: [c["caseId"] for c in r["cases"]] for r in CASES}, {k: list(v) for k, v in ORACLE.items()})

    def test_each_valid_run_carries_the_oracle_expectations(self):
        for r in CASES:
            with self.subTest(r["run"]):
                self.assertEqual({c["caseId"]: c["expected"] for c in valid(r["run"])["body"]["cases"]}, ORACLE[r["run"]])

    def test_the_extra_contracts_pass_the_2_11_0_check(self):
        s, b, p = (ii.load(G211/"set"/f"{k}.json") for k in ("interpretation-snapshot", "source-bundle", "interpretation-profile"))
        D = ii.load(F/"decisions.json")
        for name, ctx, status in (("count-int", "count", "conditional"), ("temp-int", "temp", "lossy"), ("temp-int-exact", "temp-exact", "conditional")):
            with self.subTest(name):
                c, w = inputs(f"v213-{name}")
                r = c211.check_generation_contract_211(c, s, b, p, D, ii.load(F/"contexts"/f"{ctx}.json"), w)
                self.assertEqual(r["representation"]["status"], status)
                self.assertIn("virtual-equivalence-not-run", r["blockers"])

    def test_only_2_11_0_and_2_12_0_contracts_are_run(self):
        self.assertEqual({g.contract(r["contract"])["contractVersion"] for r in CASES}, {"2.11.0", "2.12.0"})


class Oracle(unittest.TestCase):
    def test_every_valid_run_passes_its_check(self):
        for r in CASES:
            with self.subTest(r["run"]): self.assertTrue(judge(valid(r["run"]), r["run"])["ok"])

    def test_every_run_matches_its_oracle(self):
        for r in CASES:
            got = valid(r["run"])["body"]
            with self.subTest(r["run"]): self.assertEqual((got["status"], [c["caseId"] for c in got["cases"] if c["verdict"] == "mismatch"]), ("passed-in-scope", []))

    def test_refused_documents_give_their_code(self):
        for x in CHECKS:
            with self.subTest(x["document"]): self.assertEqual(judge(ii.load(F/x["document"]), x["run"]), {"code": x["code"]})

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for x in CHECKS:
            with self.subTest(x["document"]), self.assertRaises(ii.Violation): v213.check(ii.load(F/x["document"]), *inputs(x["run"]))


class Boundaries(unittest.TestCase):
    """Boundary, overflow, cast and selection cases, read from the engine's own report."""

    def test_overflow_at_the_int32_bound(self):
        self.assertEqual(case("v213-count-int", "int32-max")["actual"]["value"], "2147483647")
        for cid in ("int32-max-plus-one", "max"):
            with self.subTest(cid): self.assertEqual(case("v213-count-int", cid)["actual"]["codes"], ["value.overflow"])
        self.assertEqual(case("g211-count", "max")["actual"]["value"], "4294967295")  # as Double: exact, no loss

    def test_rounding_is_half_even_and_a_loss(self):
        got = {c["caseId"]: (c["actual"]["value"], c["actual"]["losses"]) for c in valid("v213-temp-int")["body"]["cases"]}
        self.assertEqual(got, {"whole": ("22", []), "half-even-down": ("22", ["loss.rounding"]), "half-even-up": ("22", ["loss.rounding"]),
                               "negative-half": ("-2", ["loss.rounding"])})

    def test_exact_rounding_blocks_with_the_loss_recorded(self):
        self.assertEqual(case("v213-temp-int-exact", "half")["actual"], {"outcome": "blocked", "codes": ["value.inexact"], "losses": ["loss.rounding"], "warnings": [], "selections": []})

    def test_a_decimal_tenth_is_a_precision_loss_as_double(self):
        self.assertEqual(case("g211-temp-scaled", "tenths")["actual"]["losses"], ["loss.precision"])
        self.assertEqual(case("g211-temp-scaled", "normal")["actual"]["losses"], [])

    def test_selection_and_out_of_range(self):
        self.assertEqual(case("g212-select", "last")["actual"]["selections"], [{"selector": "syn-g212-select/force", "requestedIndex": 2, "selectedIndex": 2, "defaultUsed": False}])
        for cid in ("past-last", "negative"):
            with self.subTest(cid): self.assertEqual(case("g212-select", cid)["actual"]["codes"], ["mapping.input-invalid", "selector.out-of-range"])
        x = case("g212-select-default", "negative")["actual"]
        self.assertEqual((x["value"], x["warnings"], x["selections"][0]["requestedIndex"], x["selections"][0]["defaultUsed"]), ("100", ["selector.default-used"], -1, True))

    def test_the_lossy_count(self):
        self.assertEqual(valid("v213-temp-int")["body"]["summary"]["lossyOutcomes"], 3)
        self.assertEqual(valid("v213-temp-int-exact")["body"]["summary"]["lossyOutcomes"], 0)  # a blocked case is not a lossy outcome


class Rules(unittest.TestCase):
    def test_the_verdict_rules(self):
        val = {"outcome": "value", "value": "22", "type": "Int32", "unit": {"status": "known", "code": "Cel"}, "quality": "uncertain",
               "losses": ["loss.rounding"], "warnings": ["w"], "selections": []}
        exp = {"outcome": "value", "value": 22, "type": "Int32", "unit": {"status": "known", "code": "Cel"}, "losses": ["loss.rounding"], "selections": []}
        self.assertEqual(v213.verdict(exp, val), "match")  # quality and warnings not compared
        self.assertEqual(v213.verdict(dict(exp, losses=[]), val), "mismatch")
        self.assertEqual(v213.verdict(dict(exp, selections=[{"selector": "s", "requestedIndex": 0, "selectedIndex": 0, "defaultUsed": False}]), val), "mismatch")
        self.assertEqual(v213.verdict(dict(exp, value="22.0"), val), "match")
        self.assertEqual(v213.verdict(dict(exp, value="23"), val), "mismatch")
        blocked = {"outcome": "blocked", "codes": ["mapping.input-invalid", "selector.out-of-range"], "losses": [], "warnings": [], "selections": []}
        self.assertEqual(v213.verdict({"outcome": "blocked", "codes": ["mapping.input-invalid", "selector.out-of-range"]}, blocked), "match")
        self.assertEqual(v213.verdict({"outcome": "blocked", "codes": ["selector.out-of-range"]}, blocked), "mismatch")  # exact set, not one of
        self.assertEqual(v213.verdict(exp, blocked), "mismatch")
        self.assertEqual(v213.verdict({"outcome": "blocked", "codes": ["x"]}, val), "mismatch")

    def test_selection_order_is_compared(self):
        a = {"selector": "a", "requestedIndex": 0, "selectedIndex": 0, "defaultUsed": False}; b = dict(a, selector="b")
        val = {"outcome": "value", "value": "1", "type": "Double", "unit": {}, "quality": "good", "losses": [], "warnings": [], "selections": [a, b]}
        exp = {"outcome": "value", "value": "1", "type": "Double", "unit": {}, "losses": [], "selections": [b, a]}
        self.assertEqual(v213.verdict(exp, val), "mismatch")

    def test_a_mismatch_fails_the_run(self):
        c, w = inputs("v213-temp-int"); r = BY_RUN["v213-temp-int"]
        wrong = dict(ORACLE["v213-temp-int"], **{"half-even-down": dict(ORACLE["v213-temp-int"]["half-even-down"], value="23")})
        doc = v213.build("syn-v213.wrong", c, w, r["cases"], wrong)
        self.assertEqual((doc["body"]["status"], doc["body"]["summary"]["mismatched"]), ("failed", 1))
        self.assertEqual(v213.check(doc, c, w)["status"], "failed")

    def test_the_engine_is_called_as_it_is(self):
        c, w = inputs("g212-select-default"); st, set_id, m = v210.state(c, w)
        for x in BY_RUN["g212-select-default"]["cases"]:
            r = preview.run(copy.deepcopy(st), set_id, m["mappingId"], copy.deepcopy(x["samples"]), 1, copy.deepcopy(x["evaluation"]))
            got = v213.actual(c, w, x)
            with self.subTest(x["caseId"]):
                self.assertEqual(got["warnings"], sorted({i["code"] for i in r["issues"] if i["severity"] == "warning"}))
                self.assertEqual(got["selections"], [{k: s[k] for k in v213.SELECTION_FIELDS} for s in r["selections"]])

    def test_a_contract_changed_under_its_digest_is_refused(self):
        c, w = inputs("v213-temp-int"); changed = copy.deepcopy(c); changed["body"]["captureScope"] = "changed"
        with self.assertRaises(ii.Violation) as e: v213.check(valid("v213-temp-int"), changed, w)
        self.assertEqual(e.exception.code, "run.contract-mismatch")

    def test_versions_do_not_cross(self):
        old = R/"fixtures/solution-intake/virtual-run-2.10.0"
        c, w = inputs("v213-temp-int")
        with self.assertRaises(ii.Violation) as e: v210.check(valid("v213-temp-int"), c, w)
        self.assertEqual(e.exception.code, "contract.version-unsupported")
        with self.assertRaises(ii.Violation) as e: v213.check(ii.load(old/"valid/g23-temp.json"), c, w)
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_no_wire_or_intake_entry_takes_a_virtual_run(self):
        with self.assertRaises(ii.Violation) as e: ii.check(valid("g212-select"))
        self.assertEqual(e.exception.code, "contract.kind-unknown")

    def test_checking_changes_no_input_and_reads_no_file(self):
        docs = {r["run"]: valid(r["run"]) for r in CASES}; ins = {r["run"]: inputs(r["run"]) for r in CASES}
        for k in docs: v213.check(docs[k], *ins[k])
        before = copy.deepcopy((docs, ins))
        def refuse(*a, **k): raise AssertionError("file access during the check")
        with patch.object(builtins, "open", refuse):
            for k in docs: v213.check(docs[k], *ins[k])
        self.assertEqual((docs, ins), before)


if __name__ == "__main__":
    unittest.main()
