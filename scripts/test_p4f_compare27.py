"""P4-F stage A, SI02: comparing two editor 2.7.0 generation contracts (fixtures/solution-intake/compare-2.7.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the comparison function; the
oracle writer also declared which pairs converge. A comparison merges nothing and never decides that two contracts are
the same: a merge stays a reviewer's explicit decision. Fixtures are synthetic and imply no product support."""
import builtins, copy, io, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_compare_27 as cmp, interpretation_contracts_24 as c24, interpretation_contracts_27 as c27, interpretation_intake as ii

F = R/"fixtures/solution-intake/compare-2.7.0"
PAIRS = json.loads((F/"pairs.json").read_text(encoding="utf-8"))["pairs"]
ORACLE = {p["pair"]: p["expected"] for p in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["pairs"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


def wire(manifest): return {(e["kind"], e["id"], e["version"]): (manifest.parent/e["file"]).read_bytes() for e in json.loads(manifest.read_text(encoding="utf-8"))}


W = wire(F/"wire/manifest.json")


def side(s):
    c = ii.load(F/s["contract"]); check = c27.check_generation_contract_27 if c["contractVersion"] == "2.7.0" else c24.check_generation_contract_24
    return c, check(c, *(ii.load(F/s["set"]/f"{k}.json") for k in DOCS), ii.load(F/s["decisions"]), ii.load(F/s["context"]), wire(F/s["wire"]) if "wire" in s else W)


def sides(p): return (*side(p["a"]), *side(p["b"]))


def judge(a, ra, b, rb, w=W):
    try: return cmp.compare_27(a, ra, b, rb, w)
    except ii.Violation as e: return {"refused": e.code}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_compare_27 as g
        for rel, data in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_bytes(), data)

    def test_every_pair_has_an_oracle_entry(self):
        self.assertEqual([p["pair"] for p in PAIRS], list(ORACLE))

    def test_the_two_formats_name_the_value_differently(self):
        a, _, b, _ = sides(next(p for p in PAIRS if p["pair"] == "converge"))
        self.assertNotEqual(a["body"]["endpoint"]["nodeKey"], b["body"]["endpoint"]["nodeKey"])
        self.assertNotEqual(a["body"]["snapshotRef"]["digest"], b["body"]["snapshotRef"]["digest"])


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        for p in PAIRS:
            with self.subTest(p["pair"]): self.assertEqual(judge(*sides(p)), ORACLE[p["pair"]])

    def test_the_order_of_the_two_sides_does_not_matter(self):
        for p in PAIRS:
            if "refused" in ORACLE[p["pair"]]: continue
            a, ra, b, rb = sides(p)
            with self.subTest(p["pair"]): self.assertEqual(judge(b, rb, a, ra), ORACLE[p["pair"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for p in PAIRS:
            if "refused" in ORACLE[p["pair"]]:
                with self.subTest(p["pair"]), self.assertRaises(ii.Violation): cmp.compare_27(*sides(p), W)

    def test_nothing_is_merged(self):
        for p in PAIRS:
            got = ORACLE[p["pair"]]
            if "refused" in got: continue
            with self.subTest(p["pair"]):
                self.assertEqual(set(got), {"relation", "differs", "confirmation", "sides", "inputTransform"})
                self.assertEqual(got["inputTransform"]["compared"], "not-compared")
                self.assertEqual(len(got["sides"]), 2)

    def test_the_inputs_are_not_changed(self):
        p = next(p for p in PAIRS if p["pair"] == "converge"); args = sides(p); before = copy.deepcopy(args)
        judge(*args)
        self.assertEqual(args, before)


class NoFiles(unittest.TestCase):
    def test_comparing_opens_no_file(self):
        loaded = [(p, sides(p)) for p in PAIRS]
        for p, args in loaded: judge(*args)  # warm the schema caches
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for p, args in loaded:
                with self.subTest(p["pair"]): self.assertEqual(judge(*args), ORACLE[p["pair"]])


if __name__ == "__main__":
    unittest.main()
