"""P4-F stage A: editor 2.3.0 semantic contexts (fixtures/solution-intake/semantic-context-2.3.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. The 2.2.0 (D0)
checks and adoption stay as they were and refuse a 2.3.0 document. The fixtures are synthetic: passing says the contract
can record and check a reviewer's declarations, not that any business context is confirmed."""
import builtins, copy, io, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_adoption as ad, interpretation_contracts_23 as c23, interpretation_intake as ii

F = R/"fixtures/solution-intake/semantic-context-2.3.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
D0, MI02 = R/"fixtures/p4f-d0", R/"fixtures/mi02/valid"


def wire(manifest):
    return {(e["kind"], e["id"], e["version"]): (F/"wire"/e["file"]).read_bytes() for e in json.loads((F/manifest).read_text(encoding="utf-8"))}


def inputs(case): return ii.load(F/case["context"]), wire(case["wire"]), [ii.load(F/p) for p in case["previous"]]


def judge(context, w, previous):
    try: return c23.check_semantic_context_23(context, w, previous)
    except ii.Violation as e: return {"refused": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_semantic_contexts_23 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual([c["case"] for c in CASES], list(ORACLE))


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for case in CASES:
            with self.subTest(case["case"]): self.assertEqual(judge(*inputs(case)), ORACLE[case["case"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        """judge() lets every other exception through, so a crash fails the oracle test instead of passing as a refusal."""
        for case in CASES:
            if "refused" in ORACLE[case["case"]]:
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c23.check_semantic_context_23(*inputs(case))


class Meaning(unittest.TestCase):
    def test_who_confirmed_is_not_part_of_the_meaning(self):
        ctx = ii.load(F/"valid/state.json"); other = copy.deepcopy(ctx)
        conf = other["body"]["workScope"]["confirmation"]; conf.update(reviewer="synthetic-reviewer-c", reason="checked again", decidedAt="2026-12-19T00:00:00Z")
        other["digest"] = ii.digest(other)
        self.assertNotEqual(other["digest"], ctx["digest"])
        self.assertEqual(c23.projection(other), c23.projection(ctx))

    def test_list_and_key_order_do_not_change_the_result(self):
        rng = random.Random(23)
        def shuffle(v):
            if isinstance(v, dict):
                keys = list(v); rng.shuffle(keys); return {k: shuffle(v[k]) for k in keys}
            return [shuffle(x) for x in v] if isinstance(v, list) else v
        for case in CASES:
            context, w, previous = inputs(case)
            if "refused" in ORACLE[case["case"]] or not context["body"]["codeDictionary"]["entries"]: continue
            moved = shuffle(context); rng.shuffle(moved["body"]["codeDictionary"]["entries"]); moved["digest"] = ii.digest(moved)
            with self.subTest(case["case"]): self.assertEqual(judge(moved, w, previous), ORACLE[case["case"]])


class D0Unchanged(unittest.TestCase):
    """The 2.2.0 checks take no 2.3.0 document, and D0 adoption refuses one with a contract code."""
    def test_the_2_2_0_checks_refuse_a_2_3_0_document(self):
        ctx = ii.load(F/"valid/temp.json")
        with self.assertRaises(ii.Violation) as e: ii.check(ctx)
        self.assertEqual(e.exception.code, "contract.version-unsupported")
        with self.assertRaises(ii.Violation) as e: ii.check_semantic_context(ctx, None, [], {})
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_2_3_0_check_refuses_the_d0_context(self):
        with self.assertRaises(ii.Violation) as e: c23.check_semantic_context_23(ii.load(D0/"editor/semantic-context.json"), {})
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def d0_files(self):
        files = {r: (MI02/f"{k}.json").read_bytes() for r, k in ad.MIMIR_ROLES}
        for _, role, _, path in ad.EDITOR_ROLES: files[role] = (D0/path).read_bytes()
        for i in range(1, 6): files[f"decision-{i}"] = (D0/f"editor/decision-{i}.json").read_bytes()
        files["oracle-result"] = (D0/"oracle/result.json").read_bytes()
        files["input-manifest"] = (R/"fixtures/p4f-d0-adoption/mimir-input-manifest.json").read_bytes()
        names = {"source-definition": "source-definition.json", "semantic-definition": "semantic-definition.json", "target-instance": "target-instance.json", "mapping-set": "mapping-set.json"}
        return files, {k: (D0/"wire"/names[kind]).read_bytes() for k, kind, _ in ad.WIRE}

    def test_d0_adoption_check_still_passes(self):
        files, w = self.d0_files(); ad.check(files, w)

    def test_d0_adoption_refuses_a_2_3_0_context(self):
        files, w = self.d0_files(); files["semantic-context"] = (F/"valid/temp.json").read_bytes()
        with self.assertRaises(ad.Refused) as e: ad.check(files, w)
        self.assertEqual(e.exception.code, "pin.semantic-context-mismatch")  # the D0 generation contract pins its own 2.2.0 context


class NoFiles(unittest.TestCase):
    def test_judging_opens_no_file(self):
        loaded = [(case, inputs(case)) for case in CASES]
        ii._validator("semantic-context", "2.3.0")
        for kind, version in {("semantic-definition", json.loads(b)["schemaVersion"]) for _, (_, w, _) in loaded for b in w.values()}: c23._wire_validator(kind, version)
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for case, args in loaded:
                with self.subTest(case["case"]): self.assertEqual(judge(*args), ORACLE[case["case"]])


if __name__ == "__main__":
    unittest.main()
