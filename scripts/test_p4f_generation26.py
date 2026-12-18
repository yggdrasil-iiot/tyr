"""P4-F stage A: editor 2.6.0 generation contracts, record-mapping shape (fixtures/solution-intake/generation-contract-2.6.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. A valid contract
can still be blocked, and none is ready for a conversion plan: no graph is evaluated and no virtual case is run. The
2.5.0 template shape, the 2.4.0 graph shape, the 2.3.0 single-mapping shape and the 2.2.0 (D0) checks stay as they were. Fixtures are synthetic and imply no product support."""
import builtins, copy, io, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_23 as c23, interpretation_contracts_24 as c24, interpretation_contracts_25 as c25, interpretation_contracts_26 as c26, interpretation_intake as ii

F = R/"fixtures/solution-intake/generation-contract-2.6.0"
F24 = R/"fixtures/solution-intake/generation-contract-2.4.0"
F25 = R/"fixtures/solution-intake/generation-contract-2.5.0"
META = json.loads((F/"cases.json").read_text(encoding="utf-8"))
CASES = META["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


def wire(folder=F): return {(e["kind"], e["id"], e["version"]): (folder/"wire"/e["file"]).read_bytes() for e in json.loads((folder/"wire/manifest.json").read_text(encoding="utf-8"))}


def inputs(case):
    s, b, p = (ii.load(F/META["set"]/f"{k}.json") for k in DOCS)
    return ii.load(F/case["contract"]), s, b, p, ii.load(F/META["decisions"]), ii.load(F/case["context"]), wire()


def judge(*args):
    try: return c26.check_generation_contract_26(*args)
    except ii.Violation as e: return {"refused": e.code}


def valid_cases(): return [c for c in CASES if "refused" not in ORACLE[c["case"]]]


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_generation_contracts_26 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["case"] for c in CASES], list(ORACLE))

    def test_the_record_compiles_and_its_member_classes_are_the_written_ones(self):
        import record_mappings as rm
        r = json.loads((F/"wire/record.json").read_text(encoding="utf-8")); t = json.loads((F/"wire/template.json").read_text(encoding="utf-8"))
        a = rm.compile(r, t, None)
        got = c26.member_accounts(r, a["generated"], {(d["id"], d["version"]): d for d in a["sourceSnapshots"]})
        self.assertEqual(got, ii.load(F/"valid/drop.json")["body"]["assembly"]["memberAccounts"])


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for case in CASES:
            with self.subTest(case["case"]): self.assertEqual(judge(*inputs(case)), ORACLE[case["case"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for case in CASES:
            if "refused" in ORACLE[case["case"]]:
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c26.check_generation_contract_26(*inputs(case))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in valid_cases():
            with self.subTest(case["case"]): self.assertEqual(ORACLE[case["case"]]["blockers"][-1], "virtual-equivalence-not-run")

    def test_list_order_does_not_change_the_result(self):
        rng = random.Random(26)
        for case in valid_cases():
            args = list(inputs(case)); d = copy.deepcopy(args[0]); b = d["body"]
            for k in ("valueFacts", "nodeAccounts", "containedNodes", "inboundWrites", "exclusions", "inputBindings"): rng.shuffle(b[k])
            rng.shuffle(b["closure"]["nodeIds"]); rng.shuffle(b["closure"]["edgeIds"])
            for f in b["valueFacts"]: rng.shuffle(f["claimsConsidered"])
            d["digest"] = ii.digest(d); args[0] = d
            with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


class Shapes(unittest.TestCase):
    def test_the_earlier_entries_refuse_a_2_6_0_contract(self):
        args = list(inputs(CASES[0]))
        for check in (c25.check_generation_contract_25, c24.check_generation_contract_24, c23.check_generation_contract_23):
            with self.subTest(check.__name__), self.assertRaises(ii.Violation) as e: check(*args)
            self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_2_0_checks_refuse_a_2_6_0_contract(self):
        with self.assertRaises(ii.Violation) as e: ii.check(ii.load(F/"valid/temp.json"))
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_4_0_cases_are_unchanged(self):
        # 2.6.0 shares the 2.4.0 checks through c24.assess; the 2.4.0 and 2.5.0 oracles still hold.
        meta = json.loads((F24/"cases.json").read_text(encoding="utf-8"))
        oracle = {c["case"]: c["expected"] for c in json.loads((F24/"oracle.json").read_text(encoding="utf-8"))["cases"]}
        w = wire(F24); ds = ii.load(F24/"decisions.json"); s, b, p = (ii.load(F24/"set"/f"{k}.json") for k in DOCS)
        for case in meta["cases"]:
            try: got = c24.check_generation_contract_24(ii.load(F24/case["contract"]), s, b, p, ds, ii.load(F24/case["context"]), w)
            except ii.Violation as e: got = {"refused": e.code}
            with self.subTest(case["case"]): self.assertEqual(got, oracle[case["case"]])


    def test_the_2_5_0_cases_are_unchanged(self):
        meta = json.loads((F25/"cases.json").read_text(encoding="utf-8"))
        oracle = {c["case"]: c["expected"] for c in json.loads((F25/"oracle.json").read_text(encoding="utf-8"))["cases"]}
        w = wire(F25); ds = ii.load(F25/meta["decisions"]); s, b, p = (ii.load(F25/meta["set"]/f"{k}.json") for k in DOCS)
        for case in meta["cases"]:
            try: got = c25.check_generation_contract_25(ii.load(F25/case["contract"]), s, b, p, ds, ii.load(F25/case["context"]), w)
            except ii.Violation as e: got = {"refused": e.code}
            with self.subTest(case["case"]): self.assertEqual(got, oracle[case["case"]])


class NoFiles(unittest.TestCase):
    def test_judging_opens_no_file(self):
        loaded = [(case, inputs(case)) for case in CASES]
        for kind, v in (("semantic-context", "2.3.0"), ("generation-contract", "2.6.0"), ("review-decision", "2.0.0")): ii._validator(kind, v)
        for case, args in loaded: judge(*args)  # warm the schema caches the materialization uses
        for kind in DOCS: ii._validator(kind, "1.1.0")
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for case, args in loaded:
                with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


if __name__ == "__main__":
    unittest.main()
