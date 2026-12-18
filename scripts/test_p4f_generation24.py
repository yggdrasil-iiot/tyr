"""P4-F stage A: editor 2.4.0 generation contracts, graph shape (fixtures/solution-intake/generation-contract-2.4.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. A valid contract
can still be blocked, and none is ready for a conversion plan: no graph is evaluated and no virtual case is run. The
2.3.0 single-mapping shape and the 2.2.0 (D0) checks stay as they were. Fixtures are synthetic and imply no product support."""
import builtins, copy, io, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_23 as c23, interpretation_contracts_24 as c24, interpretation_intake as ii

F = R/"fixtures/solution-intake/generation-contract-2.4.0"
F23 = R/"fixtures/solution-intake/generation-contract-2.3.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


def wire(folder=F): return {(e["kind"], e["id"], e["version"]): (folder/"wire"/e["file"]).read_bytes() for e in json.loads((folder/"wire/manifest.json").read_text(encoding="utf-8"))}


def inputs(case):
    s, b, p = (ii.load(F/"set"/f"{k}.json") for k in DOCS)
    return ii.load(F/case["contract"]), s, b, p, ii.load(F/"decisions.json"), ii.load(F/case["context"]), wire()


def judge(*args):
    try: return c24.check_generation_contract_24(*args)
    except ii.Violation as e: return {"refused": e.code}


def valid_cases(): return [c for c in CASES if "refused" not in ORACLE[c["case"]]]


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_generation_contracts_24 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["case"] for c in CASES], list(ORACLE))

    def test_the_set_is_a_valid_1_1_0_snapshot(self):
        s, b, p = (ii.load(F/"set"/f"{k}.json") for k in DOCS)
        ii.check_pinned(s, b, p); self.assertEqual(s["contractVersion"], "1.1.0")


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for case in CASES:
            with self.subTest(case["case"]): self.assertEqual(judge(*inputs(case)), ORACLE[case["case"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for case in CASES:
            if "refused" in ORACLE[case["case"]]:
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c24.check_generation_contract_24(*inputs(case))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in valid_cases():
            with self.subTest(case["case"]): self.assertEqual(ORACLE[case["case"]]["blockers"][-1], "virtual-equivalence-not-run")

    def test_list_order_does_not_change_the_result(self):
        rng = random.Random(24)
        for case in valid_cases():
            args = list(inputs(case)); d = copy.deepcopy(args[0]); b = d["body"]
            for k in ("valueFacts", "nodeAccounts", "containedNodes", "inboundWrites", "exclusions", "inputBindings"): rng.shuffle(b[k])
            rng.shuffle(b["assembly"]["sources"]); rng.shuffle(b["assembly"]["graphs"])
            rng.shuffle(b["closure"]["nodeIds"]); rng.shuffle(b["closure"]["edgeIds"])
            for f in b["valueFacts"]: rng.shuffle(f["claimsConsidered"])
            d["digest"] = ii.digest(d); args[0] = d
            with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


class Shapes(unittest.TestCase):
    def test_the_2_3_0_entry_refuses_a_2_4_0_contract(self):
        c = CASES[0]; args = list(inputs(c))
        with self.assertRaises(ii.Violation) as e: c23.check_generation_contract_23(*args)
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_2_0_checks_refuse_a_2_4_0_contract(self):
        with self.assertRaises(ii.Violation) as e: ii.check(ii.load(F/"valid/temp.json"))
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_3_0_cases_are_unchanged(self):
        # The 2.3.0 checker is shared through helpers; its own oracle still holds.
        cases = json.loads((F23/"cases.json").read_text(encoding="utf-8"))["cases"]
        oracle = {c["case"]: c["expected"] for c in json.loads((F23/"oracle.json").read_text(encoding="utf-8"))["cases"]}
        w = wire(F23); ds = ii.load(F23/"decisions.json")
        for case in cases:
            s, b, p = (ii.load(F23/case["set"]/f"{k}.json") for k in DOCS)
            try: got = c23.check_generation_contract_23(ii.load(F23/case["contract"]), s, b, p, ds, ii.load(F23/case["context"]), w)
            except ii.Violation as e: got = {"refused": e.code}
            with self.subTest(case["case"]): self.assertEqual(got, oracle[case["case"]])


class NoFiles(unittest.TestCase):
    def test_judging_opens_no_file(self):
        loaded = [(case, inputs(case)) for case in CASES]
        for kind, v in (("semantic-context", "2.3.0"), ("generation-contract", "2.3.0"), ("generation-contract", "2.4.0"), ("review-decision", "2.0.0")): ii._validator(kind, v)
        for kind in DOCS: ii._validator(kind, "1.1.0")
        for b in wire().values():
            d = json.loads(b); c23._wire_validator(d["kind"], d["schemaVersion"])
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for case, args in loaded:
                with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


if __name__ == "__main__":
    unittest.main()
