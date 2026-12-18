"""P4-F C4a: editor 2.16.0 conversion plans (fixtures/solution-intake/conversion-plan-2.16.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker; the subjects' own
check results it was given come from the merged checkers of earlier versions, which are not under test here. Fixtures are
synthetic and imply no product support."""
import builtins, copy, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_conversion_plans_216 as cp, interpretation_intake as ii
import generate_conversion_plans_216 as g

F = g.OUT
META = json.loads((F/"cases.json").read_text(encoding="utf-8"))
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))
EXPECTED = {c["case"]: c["expected"] for c in ORACLE["cases"]}
SPLIT_EXPECTED = {c["split"]: c["expected"] for c in ORACLE["splits"]}
CASE = {c["id"]: c for c in META["cases"]}


def judge(case, doc=None):
    s, given, run = g.subject(case["given"])
    try: return cp.check(doc if doc is not None else ii.load(F/case["plan"]), s, given, run)
    except ii.Violation as e: return {"code": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        for rel, text in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_text(encoding="utf-8"), text)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["id"] for c in META["cases"]], list(EXPECTED))
        self.assertEqual([c["id"] for c in META["splits"]], list(SPLIT_EXPECTED))

    def test_every_valid_and_refused_plan_is_a_case(self):
        named = {c["plan"] for c in META["cases"]}
        for folder in ("valid", "refused"):
            for p in (F/folder).glob("*.json"):
                with self.subTest(p.name): self.assertIn(f"{folder}/{p.name}", named)


class Oracle(unittest.TestCase):
    def test_every_case_matches_the_oracle(self):
        for cid, case in CASE.items():
            with self.subTest(cid): self.assertEqual(judge(case), EXPECTED[cid])

    def test_every_split_matches_the_oracle(self):
        for c in META["splits"]:
            with self.subTest(c["id"]): self.assertEqual(cp.split(c["blockers"]), SPLIT_EXPECTED[c["id"]])


class Plans(unittest.TestCase):
    def test_a_plan_is_computed_the_same_each_time(self):
        for n, spec in g.SUBJECTS.items():
            with self.subTest(n): self.assertEqual(cp.build(f"synthetic/c4a/plan-{n}", *g.subject(spec)), ii.load(F/"valid"/f"{n}.json"))

    def test_only_a_passed_run_clears_virtual_equivalence_not_run(self):
        for n in g.SUBJECTS:
            b = ii.load(F/"valid"/f"{n}.json")["body"]
            with self.subTest(n):
                self.assertEqual("virtual-equivalence-not-run" in b["blockers"], b["axes"]["virtualTest"]["status"] == "not-run")
                self.assertEqual("virtual-test-failed" in b["blockers"], b["axes"]["virtualTest"]["status"] == "failed")
                self.assertEqual(b["run"] is None, b["axes"]["virtualTest"]["status"] == "not-run")

    def test_a_candidate_has_no_blocker_and_pins_the_workspace(self):
        for n in g.SUBJECTS:
            b = ii.load(F/"valid"/f"{n}.json")["body"]
            with self.subTest(n):
                self.assertEqual(b["status"] == "candidate", not b["blockers"])
                self.assertEqual(b["basis"]["workspace"] is not None, b["status"] == "candidate")
                self.assertEqual(b["axes"]["approval"], {"status": "not-requested", "reasons": []})

    def test_every_blocker_of_the_subject_stays_on_one_axis(self):
        for n, spec in g.SUBJECTS.items():
            if "template" in spec: continue
            s, given, run = g.subject(spec); b = ii.load(F/"valid"/f"{n}.json")["body"]
            kept = [x for x in cp.subject_result(s, given)["blockers"] if x != "virtual-equivalence-not-run"] + cp.earlier_flow(s, given["wire"])
            with self.subTest(n):
                placed = [x for a in cp.AXES if a != "virtualTest" for x in b["axes"][a]["reasons"]]
                self.assertEqual(sorted(placed), sorted(kept))

    def test_the_template_is_not_representable_by_existing_contracts(self):
        b = ii.load(F/"valid/t214-mes-a.json")["body"]
        self.assertEqual(b["axes"]["representability"]["status"], "blocked")
        self.assertIn("editor-only:object-template", b["blockers"]); self.assertIsNone(b["target"]); self.assertIsNone(b["run"])

    def test_a_blocked_plan_does_not_go_stale_on_unrelated_documents(self):
        self.assertEqual(judge(CASE["stale-blocked-workspace-changed"])["status"], "blocked")
        self.assertEqual(judge(CASE["stale-candidate-workspace-changed"]), {"code": "plan.stale"})

    def test_a_subject_refusal_keeps_its_own_code(self):
        self.assertEqual(judge(CASE["refused-subject-check-refused"]), {"code": "pin.semantic-context-mismatch"})


class Boundaries(unittest.TestCase):
    def test_no_intake_or_adoption_entry_takes_a_2_16_0_plan(self):
        # conversion-plan 2.0.0 and 2.2.0 are the D0 kind; the D0 adoption entry checks its plan with check_plan_d0.
        plan = ii.load(F/"valid/g211-recipe-a-run.json")
        self.assertEqual(ii.VERSIONS["conversion-plan"], ("2.0.0", "2.2.0"))
        with self.assertRaises(ii.Violation) as e: ii.check(plan)
        self.assertEqual(e.exception.code, "contract.version-unsupported")
        with patch.object(ii, "_d0_snapshot", lambda s: None), self.assertRaises(ii.Violation) as e:
            ii.check_plan_d0(plan, None, None, None, bundle=None, semantic_context=None, generation_contract=None, wire=None, oracle_result=None)
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_a_valid_earlier_contract_keeps_its_earlier_result(self):
        # 2.11.0 RULES.md section 4: the value-flow rule blocks the conversion; the 2.4.0 check itself still passes.
        s, given, run = g.subject(g.SUBJECTS["g24-temp-failed"])
        self.assertNotIn("value-flow", " ".join(cp.subject_result(s, given)["blockers"]))
        self.assertEqual(cp.earlier_flow(s, given["wire"]), ["value-flow:syn-calc-temp:temp:graph.output-unit"])

    def test_checks_change_nothing_and_read_no_file(self):
        case = CASE["valid-g211-recipe-a-run"]; doc = ii.load(F/case["plan"]); s, given, run = g.subject(case["given"])
        before = copy.deepcopy((doc, s, given, run))
        with patch.object(builtins, "open", side_effect=AssertionError("file read")), patch.object(Path, "read_text", side_effect=AssertionError("file read")), \
             patch.object(Path, "read_bytes", side_effect=AssertionError("file read")):
            cp.check(doc, s, given, run)
        self.assertEqual((doc, s, given, run), before)


if __name__ == "__main__": unittest.main()
