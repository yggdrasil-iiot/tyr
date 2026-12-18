"""P4-F C2b-2: editor 2.12.0 generation contracts with bounded selectors
(fixtures/solution-intake/generation-contract-2.12.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. The selector
rule is compared with the preview engine: the valid cases run to a value, an index outside the candidates fails or uses
the default as the policy says, and the refused flows fail there with the same engine code when that candidate is
chosen. Fixtures are synthetic and imply no product support."""
import copy, json, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_211 as c211, interpretation_contracts_212 as c212
import interpretation_intake as ii, interpretation_virtual_runs_210 as v210, preview
from test_p4f_contracts211 import flow, K, s, n, S, N

F = R/"fixtures/solution-intake/generation-contract-2.12.0"
META = json.loads((F/"cases.json").read_text(encoding="utf-8"))
CASES = META["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
WIRE = {(e["kind"], e["id"], e["version"]): (F/"wire"/e["file"]).read_bytes() for e in json.loads((F/"wire/manifest.json").read_text(encoding="utf-8"))}
CASE = {c["case"]: c for c in CASES}


def inputs(case, contract=None):
    s_, b, p = (ii.load(F/META["set"]/f"{k}.json") for k in DOCS)
    return contract or ii.load(F/case["contract"]), s_, b, p, ii.load(F/META["decisions"]), ii.load(F/case["context"]), WIRE


def judge(*args):
    try: return c212.check_generation_contract_212(*args)
    except ii.Violation as e: return {"refused": {"code": e.code, "ref": str(e).split(" at ", 1)[1] if " at " in str(e) else None}}


def refused(name, change):
    """The case `name` with its contract changed by `change` (body edited, digest restamped)."""
    d = copy.deepcopy(ii.load(F/CASE[name]["contract"])); change(d["body"]); d.pop("digest"); d["digest"] = ii.digest(d)
    try: c212.check_generation_contract_212(*inputs(CASE[name], d))
    except ii.Violation as e: return e
    raise AssertionError(f"{name}: not refused")


AT = "2026-12-19T00:00:01.000Z"; OBS = "2026-12-19T00:00:00.500Z"
BASE = {"syn-g212-idx": "0100", "syn-g212-c0": "6400", "syn-g212-c1": "c800", "syn-g212-c2": "2c01"}


def engine(name, **change):
    st, sid, m = v210.state(ii.load(F/CASE[name]["contract"]), WIRE)
    samples = dict(BASE); samples.update({k.replace("_", "-"): v for k, v in change.items()})
    samples = {k: v for k, v in samples.items() if v is not None}
    env = lambda x: {"value": {"bytesHex": x}, "quality": "good", "sourceTimestamp": OBS, "serverTimestamp": OBS, "sequence": None}
    r = preview.run(copy.deepcopy(st), sid, m["mappingId"], {k: env(x) for k, x in samples.items()}, 1, {"at": AT, "triggerSequence": None})
    return (r["result"] or {}).get("value"), [i["code"] for i in r["issues"]]


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_generation_contracts_212 as g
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
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c212.check_generation_contract_212(*inputs(case))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in CASES:
            if "refused" not in ORACLE[case["case"]]:
                r = judge(*inputs(case))
                with self.subTest(case["case"]):
                    self.assertIn("virtual-equivalence-not-run", r["blockers"])
                    self.assertEqual(r["representation"]["status"], "conditional")


class Engine(unittest.TestCase):
    def test_valid_cases_run_to_the_chosen_candidate(self):
        for name in ("select", "select-default"):
            with self.subTest(name):
                self.assertEqual(engine(name), ("200", []))
                self.assertEqual(engine(name, syn_g212_idx="0000"), ("100", []))
                self.assertEqual(engine(name, syn_g212_idx="0200"), ("300", []))

    def test_out_of_range_follows_the_declared_policy(self):
        self.assertEqual(engine("select", syn_g212_idx="0500"), (None, ["selector.out-of-range", "mapping.input-invalid"]))
        for idx in ("0500", "ffff"):
            self.assertEqual(engine("select-default", syn_g212_idx=idx), ("100", ["selector.default-used"]))

    def test_the_engine_refuses_what_the_flow_rule_refuses(self):
        self.assertEqual(engine("select-index-with-unit", syn_g212_idx=None, syn_g212_idx_unit="0100"), (None, ["selector.index-type", "mapping.input-invalid"]))
        wide = dict(syn_g212_c2=None, syn_g212_c2_wide="2c010000")
        self.assertEqual(engine("select-wide-candidate", syn_g212_idx="0200", **wide), (None, ["selector.candidate-type", "mapping.input-invalid"]))
        # The engine reads only the chosen candidate; the editor refuses the graph for every index, as the workspace check does.
        self.assertEqual(engine("select-wide-candidate", **wide), ("200", []))

    def test_the_engine_accepts_a_previous_index_the_editor_refuses(self):
        self.assertEqual(engine("select-previous-index"), ("200", []))


class FlowRules(unittest.TestCase):
    def code(self, *args, **kw):
        with self.assertRaises(ii.Violation) as e: flow(*args, **kw)
        return e.exception.code, str(e.exception).rsplit(":", 1)[1]

    def sel(self, cands=("a", "b"), **extra):
        return [n("x", "bounded-selector", {"index": S("i"), **{f"candidate{k}": S(c) for k, c in enumerate(cands)}}, vt="Int16", **{"outOfRange": "reject", **extra})]

    def test_a_selector_gives_its_type_and_unit(self):
        self.assertEqual(flow(self.sel(), [s("i"), s("a"), s("b")]), {"type": "Int16", "unit": K("1"), "stage": "derived"})

    def test_the_index_is_an_integer_without_a_unit(self):
        self.assertEqual(self.code(self.sel(), [s("i", unit=K("kPa")), s("a"), s("b")]), ("editor.graph-flow-invalid", "selector.index-type"))
        self.assertEqual(self.code(self.sel(), [s("i", "Double"), s("a"), s("b")]), ("editor.graph-flow-invalid", "selector.index-type"))
        self.assertEqual(flow(self.sel(), [s("i", "UInt32"), s("a"), s("b")])["type"], "Int16")

    def test_every_candidate_is_checked_chosen_or_not(self):
        self.assertEqual(self.code(self.sel(), [s("i"), s("a"), s("b", "Int32")]), ("editor.graph-flow-invalid", "selector.candidate-type"))
        self.assertEqual(self.code(self.sel(), [s("i"), s("a"), s("b", unit=K("kPa"))]), ("editor.graph-flow-invalid", "selector.candidate-unit"))
        self.assertEqual(self.code(self.sel(), [s("i"), s("a"), s("b", unit={"status": "unknown"})]), ("editor.graph-flow-invalid", "selector.candidate-unit"))
        unknown = {"status": "unknown"}
        self.assertEqual(self.code(self.sel(unit=unknown), [s("i"), s("a", unit=unknown), s("b", unit=unknown)]), ("editor.graph-flow-invalid", "selector.candidate-unit"))

    def test_the_default_candidate_is_one_of_the_candidates(self):
        self.assertEqual(self.code(self.sel(outOfRange="default-candidate", defaultCandidate=2), [s("i"), s("a"), s("b")]),
                         ("editor.graph-flow-invalid", "selector.default-range"))
        node = self.sel(); node[0].update(outOfRange="default-candidate", defaultCandidate=1)
        self.assertEqual(flow(node, [s("i"), s("a"), s("b")])["type"], "Int16")

    def test_one_engineered_candidate_makes_the_selection_engineered(self):
        nodes = self.sel() + [n("y", "linear", {"value": N("x")}, factor="2", offset="0")]
        self.assertEqual(flow(self.sel(), [s("i"), s("a"), s("b", stage="already-engineered")])["stage"], "already-engineered")
        self.assertEqual(self.code(nodes, [s("i"), s("a"), s("b", stage="already-engineered")]), ("editor.graph-flow-invalid", "mapping.double-transform"))
        self.assertEqual(flow(nodes, [s("i"), s("a"), s("b")])["type"], "Decimal")

    def test_a_previous_index_is_refused_before_its_inputs(self):
        node = self.sel(); node[0]["inputs"]["previousIndex"] = S("i")
        with self.assertRaises(ii.Violation) as e: flow(node, [s("i", unit=K("kPa")), s("a"), s("b")])
        self.assertEqual((e.exception.code, str(e.exception)), ("editor.selector-previous-index", "editor.selector-previous-index at g:x"))


class Boundaries(unittest.TestCase):
    def test_only_selectors_are_added(self):
        self.assertEqual(c212.OPS - c211.OPS, {"bounded-selector"})

    def test_versions_do_not_cross(self):
        args = inputs(CASE["select"])
        with self.assertRaises(ii.Violation) as e: c211.check_generation_contract_211(*args)
        self.assertEqual(e.exception.code, "contract.version-unsupported")
        old = R/"fixtures/solution-intake/generation-contract-2.11.0"
        with self.assertRaises(ii.Violation) as e: c212.check_generation_contract_212(ii.load(old/"valid/count.json"), *args[1:])
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_general_intake_check_refuses_the_version(self):
        with self.assertRaises(ii.Violation): ii.check(ii.load(F/CASE["select"]["contract"]))

    def test_each_selector_adds_two_conditional_reasons(self):
        r = judge(*inputs(CASE["select"]))
        self.assertEqual(r["representation"]["reasons"], ["selector-out-of-range-unverified:syn-g212-select:force", "selector-unselected-not-evaluated:syn-g212-select:force"])
        self.assertEqual(r["structure"], {"words": 0, "arrayElements": 0, "selectors": 1})

    def test_a_2_11_0_result_has_no_selector_count(self):
        import test_p4f_contracts211 as t211
        r = c211.check_generation_contract_211(*t211.inputs(t211.CASE["count"]))
        self.assertEqual(r["structure"], {"words": 2, "arrayElements": 0})

    def test_the_selection_policy_names_the_out_of_range_field(self):
        e = refused("select", lambda b: b["policies"].update(selection={"status": "referenced", "field": "temporalPolicy"}))
        self.assertEqual((e.code, str(e)), ("editor.policy-invalid", "editor.policy-invalid at selection"))

    def test_selector_declarations(self):
        decl = lambda f: lambda b: f(b["structure"]["selectors"][0])
        cases = {"fewer candidates": decl(lambda x: x.update(candidateNodeIds=x["candidateNodeIds"][:2])),
                 "other graph node": decl(lambda x: x.update(nodeId="other"))}
        for label, change in cases.items():
            with self.subTest(label):
                e = refused("select", change)
                self.assertEqual((e.code, str(e)), ("editor.selector-mismatch", "editor.selector-mismatch at syn-g212-select:force"))
        e = refused("select-default", decl(lambda x: x.update(defaultCandidate=1)))
        self.assertEqual(e.code, "editor.selector-mismatch")
        e = refused("select", lambda b: b["structure"]["selectors"].append(dict(b["structure"]["selectors"][0], graphId="syn-g212-other")))
        self.assertEqual((e.code, str(e)), ("editor.selector-mismatch", "editor.selector-mismatch at n.t-sel"))
        e = refused("select", decl(lambda x: x.update(decisionRef=next(a for a in inputs(CASE["select"])[0]["body"]["nodeAccounts"] if a["nodeId"] == "n.t-force")["decisionRef"])))
        self.assertEqual(e.code, "editor.decision-endpoint-mismatch")

    def test_the_selecting_node_is_represented_by_the_selector(self):
        def change(b):
            for a in b["nodeAccounts"]:
                if a["nodeId"] == "n.t-sel": a.pop("graphNodes"); a.update(account="not-represented", reason="opaque")
        e = refused("select", change)
        self.assertEqual((e.code, str(e)), ("editor.node-account-invalid", "editor.node-account-invalid at n.t-sel"))


if __name__ == "__main__":
    unittest.main()
