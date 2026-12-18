"""P4-F stage A, SI04: words, array elements and objects at scattered addresses under the editor 2.7.0 rules
(fixtures/solution-intake/structure-2.7.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. No rule or code
is added for SI04: the cases show that every structure and address claim is kept and accounted, that word decoding and
array elements are refused in a graph, and that an imitation of a join is unsupported. Nothing is assembled or run.
Fixtures are synthetic and imply no product support."""
import json, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_27 as c27, interpretation_intake as ii

F = R/"fixtures/solution-intake/structure-2.7.0"
META = json.loads((F/"cases.json").read_text(encoding="utf-8"))
CASES = META["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
WIRE = {(e["kind"], e["id"], e["version"]): (F/"wire"/e["file"]).read_bytes() for e in json.loads((F/"wire/manifest.json").read_text(encoding="utf-8"))}


def inputs(case):
    s, b, p = (ii.load(F/META["set"]/f"{k}.json") for k in DOCS)
    return ii.load(F/case["contract"]), s, b, p, ii.load(F/META["decisions"]), ii.load(F/case["context"]), WIRE


def judge(*args):
    try: return c27.check_generation_contract_27(*args)
    except ii.Violation as e: return {"refused": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_structure_27 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["case"] for c in CASES], list(ORACLE))

    def test_typed_solution_tags_cannot_carry_words_or_arrays(self):
        # The reason 2.4.0 gives for leaving out decode-u32-words and array-element.
        schema = json.loads((R/"contracts/2.7.0/source-definition.schema.json").read_text(encoding="utf-8"))
        text = json.dumps(schema)
        self.assertIn('"valueType": {"enum": ["Int32", "Double", "Boolean", "String"]}', text)
        self.assertNotIn("UInt16", text)


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for case in CASES:
            with self.subTest(case["case"]): self.assertEqual(judge(*inputs(case)), ORACLE[case["case"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for case in CASES:
            if "refused" in ORACLE[case["case"]]:
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c27.check_generation_contract_27(*inputs(case))

    def test_every_address_and_structure_claim_is_kept(self):
        for case in CASES:
            if "refused" in ORACLE[case["case"]]: continue
            roles = {x["claimId"]: x["role"] for x in ii.load(F/case["contract"])["body"]["claimAccounts"]}
            with self.subTest(case["case"]):
                self.assertTrue(any(r == "address" for r in roles.values()))
                if case["case"] in ("total", "total-imitation", "slot-2"): self.assertTrue(any(r == "structure" for r in roles.values()))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in CASES:
            if "refused" not in ORACLE[case["case"]]:
                with self.subTest(case["case"]): self.assertEqual(ORACLE[case["case"]]["blockers"][-1], "virtual-equivalence-not-run")


if __name__ == "__main__":
    unittest.main()
