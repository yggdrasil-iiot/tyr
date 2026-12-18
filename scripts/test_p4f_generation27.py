"""P4-F stage A: editor 2.7.0 generation contracts, claim roles and representation (fixtures/solution-intake/generation-contract-2.7.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. A valid contract
can still be blocked, and none is ready for a conversion plan: no graph is evaluated, no scale value is compared and no
virtual case is run. The 2.6.0 to 2.3.0 shapes and the 2.2.0 (D0) checks stay as they were. Fixtures are synthetic and
imply no product support."""
import builtins, copy, io, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_23 as c23, interpretation_contracts_24 as c24, interpretation_contracts_25 as c25, interpretation_contracts_26 as c26
import interpretation_contracts_27 as c27, interpretation_intake as ii

SI = R/"fixtures/solution-intake"
F = SI/"generation-contract-2.7.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


def wire(folder=F): return {(e["kind"], e["id"], e["version"]): (folder/"wire"/e["file"]).read_bytes() for e in json.loads((folder/"wire/manifest.json").read_text(encoding="utf-8"))}


def inputs(case, folder=F, w=None):
    s, b, p = (ii.load(folder/case["set"]/f"{k}.json") for k in DOCS)
    return ii.load(folder/case["contract"]), s, b, p, ii.load(folder/case["decisions"]), ii.load(folder/case["context"]), w or wire(folder)


def judge(*args):
    try: return c27.check_generation_contract_27(*args)
    except ii.Violation as e: return {"refused": e.code}


def valid_cases(): return [c for c in CASES if "refused" not in ORACLE[c["case"]]]


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_generation_contracts_27 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["case"] for c in CASES], list(ORACLE))

    def test_the_kepware_like_scale_claim_is_not_named_scale(self):
        # The case for the scale role: 2.3.0 to 2.6.0 look for the field name `scale` and would not see this claim.
        s = ii.load(SI/"synthetic-1.1.0/synthetic-kepware-like/interpretation-snapshot.json")
        fields = {c["claimId"]: c["subject"]["field"] for c in s["body"]["claims"]}
        self.assertEqual(fields["c.k-d1-speed-scale"], "scaling")


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for case in CASES:
            with self.subTest(case["case"]): self.assertEqual(judge(*inputs(case)), ORACLE[case["case"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for case in CASES:
            if "refused" in ORACLE[case["case"]]:
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c27.check_generation_contract_27(*inputs(case))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in valid_cases():
            with self.subTest(case["case"]): self.assertEqual(ORACLE[case["case"]]["blockers"][-1], "virtual-equivalence-not-run")

    def test_list_order_does_not_change_the_result(self):
        rng = random.Random(27)
        for case in valid_cases():
            args = list(inputs(case)); d = copy.deepcopy(args[0]); b = d["body"]
            for k in ("valueFacts", "nodeAccounts", "claimAccounts", "containedNodes", "inboundWrites", "exclusions", "inputBindings"): rng.shuffle(b[k])
            rng.shuffle(b["closure"]["nodeIds"]); rng.shuffle(b["closure"]["edgeIds"])
            for f in b["valueFacts"]: rng.shuffle(f["claimsConsidered"])
            d["digest"] = ii.digest(d); args[0] = d
            with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])

    def test_a_cautious_declaration_stands(self):
        # A declaration more cautious than the computed representation is kept as declared.
        case = next(c for c in CASES if c["case"] == "p-temp")
        args = list(inputs(case)); d = copy.deepcopy(args[0]); d["body"]["interpretationLoss"] = "unknown"; d["digest"] = ii.digest(d); args[0] = d
        got = judge(*args)
        self.assertEqual((got["representation"]["status"], got["interpretationLoss"]), ("representable", "unknown"))


class Shapes(unittest.TestCase):
    def test_the_earlier_entries_refuse_a_2_7_0_contract(self):
        args = list(inputs(CASES[0]))
        for check in (c26.check_generation_contract_26, c25.check_generation_contract_25, c24.check_generation_contract_24, c23.check_generation_contract_23):
            with self.subTest(check.__name__), self.assertRaises(ii.Violation) as e: check(*args)
            self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_2_0_checks_refuse_a_2_7_0_contract(self):
        with self.assertRaises(ii.Violation) as e: ii.check(ii.load(F/"valid/p-temp.json"))
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_earlier_cases_are_unchanged(self):
        # 2.5.0, 2.6.0 and 2.7.0 share the 2.4.0 checks through c24.assess; the earlier oracles still hold.
        for v, check in (("2.4.0", c24.check_generation_contract_24), ("2.5.0", c25.check_generation_contract_25), ("2.6.0", c26.check_generation_contract_26)):
            folder = SI/f"generation-contract-{v}"; meta = json.loads((folder/"cases.json").read_text(encoding="utf-8"))
            oracle = {c["case"]: c["expected"] for c in json.loads((folder/"oracle.json").read_text(encoding="utf-8"))["cases"]}
            w = wire(folder); ds = ii.load(folder/meta.get("decisions", "decisions.json")); s, b, p = (ii.load(folder/meta.get("set", "set")/f"{k}.json") for k in DOCS)
            for case in meta["cases"]:
                try: got = check(ii.load(folder/case["contract"]), s, b, p, ds, ii.load(folder/case["context"]), w)
                except ii.Violation as e: got = {"refused": e.code}
                with self.subTest(f"{v}:{case['case']}"): self.assertEqual(got, oracle[case["case"]])


class NoFiles(unittest.TestCase):
    def test_judging_opens_no_file(self):
        w = wire(); loaded = [(case, inputs(case, w=w)) for case in CASES]
        for kind, v in (("semantic-context", "2.3.0"), ("generation-contract", "2.7.0"), ("generation-contract", "2.4.0"), ("review-decision", "2.0.0")): ii._validator(kind, v)
        for case, args in loaded: judge(*args)  # warm the schema caches
        for kind in DOCS: ii._validator(kind, "1.1.0")
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for case, args in loaded:
                with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


if __name__ == "__main__":
    unittest.main()
