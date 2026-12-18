"""P4-F stage A: editor 2.3.0 generation contracts, mapping assembly (fixtures/solution-intake/generation-contract-2.3.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. A valid contract
can still be blocked, and none is ready for a conversion plan: virtual equivalence is never run here. The 2.2.0 (D0)
checks stay as they were and refuse a 2.3.0 document. Fixtures are synthetic and imply no product support."""
import builtins, copy, io, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_23 as c23, interpretation_intake as ii

F = R/"fixtures/solution-intake/generation-contract-2.3.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
D0 = R/"fixtures/p4f-d0"
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


def wire(): return {(e["kind"], e["id"], e["version"]): (F/"wire"/e["file"]).read_bytes() for e in json.loads((F/"wire/manifest.json").read_text(encoding="utf-8"))}


def inputs(case):
    s, b, p = (ii.load(F/case["set"]/f"{k}.json") for k in DOCS)
    return ii.load(F/case["contract"]), s, b, p, ii.load(F/"decisions.json"), ii.load(F/case["context"]), wire()


def judge(*args):
    try: return c23.check_generation_contract_23(*args)
    except ii.Violation as e: return {"refused": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_generation_contracts_23 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["case"] for c in CASES], list(ORACLE))


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for case in CASES:
            with self.subTest(case["case"]): self.assertEqual(judge(*inputs(case)), ORACLE[case["case"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for case in CASES:
            if "refused" in ORACLE[case["case"]]:
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c23.check_generation_contract_23(*inputs(case))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in CASES:
            r = ORACLE[case["case"]]
            if "refused" not in r:
                with self.subTest(case["case"]): self.assertEqual(r["blockers"][-1], "virtual-equivalence-not-run")

    def test_list_order_does_not_change_the_result(self):
        rng = random.Random(23)
        for case in CASES:
            if "refused" in ORACLE[case["case"]]: continue
            args = list(inputs(case)); d = copy.deepcopy(args[0]); b = d["body"]
            for k in ("valueFacts", "nodeAccounts", "containedNodes", "inboundWrites", "exclusions"): rng.shuffle(b[k])
            rng.shuffle(b["closure"]["nodeIds"]); rng.shuffle(b["closure"]["edgeIds"])
            for f in b["valueFacts"]: rng.shuffle(f["claimsConsidered"])
            d["digest"] = ii.digest(d); args[0] = d
            with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


class ContainedWriteIntoClosure(unittest.TestCase):
    """The synthetic set has no contained node that writes into its container's closure; add one in memory."""
    def test_not_in_value_is_refused_when_the_contained_node_writes_into_the_closure(self):
        import generate_generation_contracts_23 as g
        docs = g.snapshot_docs(); s = copy.deepcopy(docs["interpretation-snapshot"])
        e = copy.deepcopy(next(x for x in s["body"]["referenceEdges"] if x["edgeId"] == "e.p-mode-script-write"))
        e.update(edgeId="e.p-mode-script-self", targetNodeId="n.p-mode"); s["body"]["referenceEdges"].append(e)
        s["digest"] = ii.digest(s); docs["interpretation-snapshot"] = s
        ds = g.decisions(s); mode = g.valid(docs, ds)["mode"]
        args = (mode, s, docs["source-bundle"], docs["interpretation-profile"], list(ds.values()), g.CONTEXTS["mode"], wire())
        with self.assertRaises(ii.Violation) as v: c23.check_generation_contract_23(*args)
        self.assertEqual(v.exception.code, "editor.contained-claim-invalid")


class D0Unchanged(unittest.TestCase):
    def test_the_2_2_0_checks_refuse_a_2_3_0_contract(self):
        with self.assertRaises(ii.Violation) as e: ii.check(ii.load(F/"valid/temp.json"))
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_3_0_check_refuses_the_d0_contract(self):
        c = CASES[0]; args = list(inputs(c)); args[0] = ii.load(D0/"editor/generation-contract.json")
        with self.assertRaises(ii.Violation) as e: c23.check_generation_contract_23(*args)
        self.assertEqual(e.exception.code, "contract.version-unsupported")


class NoFiles(unittest.TestCase):
    def test_judging_opens_no_file(self):
        loaded = [(case, inputs(case)) for case in CASES]
        for kind in ("semantic-context", "generation-contract"): ii._validator(kind, "2.3.0")
        for kind in DOCS: ii._validator(kind, "1.1.0"); ii._validator(kind, "1.0.0")
        ii._validator("review-decision", "2.0.0")
        for b in wire().values():
            d = json.loads(b); c23._wire_validator(d["kind"], d["schemaVersion"])
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for case, args in loaded:
                with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


if __name__ == "__main__":
    unittest.main()
