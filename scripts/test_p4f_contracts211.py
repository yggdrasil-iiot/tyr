"""P4-F C2b-1: editor 2.11.0 generation contracts (fixtures/solution-intake/generation-contract-2.11.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. The value-flow
rule is compared with the preview engine itself: the valid cases run to a value, the refused flows fail there with the
same engine code, and the earlier contracts the rule refuses are exactly the ones RULES.md section 4 lists. Fixtures are
synthetic and imply no product support."""
import copy, json, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_contracts_211 as c211, interpretation_contracts_23 as c23, interpretation_contracts_24 as c24, interpretation_contracts_27 as c27
import interpretation_intake as ii, interpretation_virtual_runs_210 as v210, preview

F = R/"fixtures/solution-intake/generation-contract-2.11.0"
META = json.loads((F/"cases.json").read_text(encoding="utf-8"))
CASES = META["cases"]
ORACLE = {c["case"]: c["expected"] for c in json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]}
DOCS = ("interpretation-snapshot", "source-bundle", "interpretation-profile")


def wire(folder):
    return {(e["kind"], e["id"], e["version"]): (folder/"wire"/e["file"]).read_bytes() for e in json.loads((folder/"wire/manifest.json").read_text(encoding="utf-8"))}


WIRE = wire(F)
CASE = {c["case"]: c for c in CASES}


def inputs(case):
    s, b, p = (ii.load(F/META["set"]/f"{k}.json") for k in DOCS)
    return ii.load(F/case["contract"]), s, b, p, ii.load(F/META["decisions"]), ii.load(F/case["context"]), WIRE


def judge(*args):
    try: return c211.check_generation_contract_211(*args)
    except ii.Violation as e: return {"refused": e.code}


def refused(name, change):
    """The case `name` with its contract changed by `change` (body edited, digest restamped)."""
    args = list(inputs(CASE[name])); d = copy.deepcopy(args[0]); change(d["body"]); d.pop("digest"); d["digest"] = ii.digest(d); args[0] = d
    try: c211.check_generation_contract_211(*args)
    except ii.Violation as e: return e
    raise AssertionError(f"{name}: not refused")


AT = "2026-12-19T00:00:01.000Z"; OBS = "2026-12-19T00:00:00.500Z"
def env(x): return {"value": x, "quality": "good", "sourceTimestamp": OBS, "serverTimestamp": OBS, "sequence": None}
SAMPLES = {"count": {"syn-g211-low": "3412", "syn-g211-high": "0100"}, "slot-2": {"syn-g211-arr": "0a00 1400 1e00 2800"},
           "recipe-a": {"syn-g211-a": "fbff"}, "recipe-b": {"syn-g211-b": "0700"}, "temp-scaled": {"syn-g211-temp": "d700"},
           "temp-linear-changes-unit": {"syn-g211-temp-count": "d700"}, "count-words-with-unit": {"syn-g211-low-count": "3412", "syn-g211-high-count": "0100"}}


def engine(name):
    st, sid, m = v210.state(ii.load(F/CASE[name]["contract"]), WIRE)
    return preview.run(copy.deepcopy(st), sid, m["mappingId"], {k: env({"bytesHex": x}) for k, x in SAMPLES[name].items()}, 1, {"at": AT, "triggerSequence": None})


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_generation_contracts_211 as g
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
                with self.subTest(case["case"]), self.assertRaises(ii.Violation): c211.check_generation_contract_211(*inputs(case))

    def test_no_contract_is_ready_for_a_plan(self):
        for case in CASES:
            if "refused" not in ORACLE[case["case"]]:
                with self.subTest(case["case"]): self.assertEqual(ORACLE[case["case"]]["blockers"][-1], "virtual-equivalence-not-run")


class Engine(unittest.TestCase):
    def test_valid_cases_run_to_a_value(self):
        want = {"count": "70196", "slot-2": "20", "recipe-a": "-5", "recipe-b": "7", "temp-scaled": "21.5"}
        for name, value in want.items():
            with self.subTest(name):
                r = engine(name); self.assertEqual(r["issues"], []); self.assertEqual(r["result"]["value"], value)

    def test_the_engine_refuses_what_the_flow_rule_refuses(self):
        for name, code in (("temp-linear-changes-unit", "graph.output-unit"), ("count-words-with-unit", "graph.input-type")):
            with self.subTest(name):
                with self.assertRaises(ii.Violation) as e: c211.check_generation_contract_211(*inputs(CASE[name]))
                self.assertEqual(e.exception.code, "editor.graph-flow-invalid"); self.assertTrue(str(e.exception).endswith(":" + code))
                self.assertIn(code, {i["code"] for i in engine(name)["issues"]})

    def test_earlier_contracts_the_flow_rule_refuses(self):
        # RULES.md section 4: the valid stage-A contracts whose graph has a linear step from unit 1 to Cel or K.
        found = set()
        for folder, glob in (("generation-contract-2.4.0", "valid/*.json"), ("generation-contract-2.7.0", "valid/*.json"), ("compare-2.7.0", "contracts/*.json")):
            d = R/"fixtures/solution-intake"/folder; w = wire(d)
            for p in sorted(d.glob(glob)):
                a = ii.load(p)["body"]["assembly"]
                if not a.get("graphs"): continue
                graphs = {c24._key(x): c23.wire_document(x, w) for x in a["graphs"]}; sources = {c24._key(x): c23.wire_document(x, w) for x in a["sources"]}
                m = next(x for x in c23.wire_document(a["mappingSet"], w)["mappings"] if x["mappingId"] == a["mappingId"])
                try: c211.value_flow(graphs, sources, c24._key(m["valueRef"]["graphRef"]), m["valueRef"]["nodeId"])
                except ii.Violation as e:
                    self.assertTrue(str(e).endswith(":graph.output-unit")); found.add(f"{folder}/{p.stem}")
        self.assertEqual(found, {"generation-contract-2.4.0/temp", "generation-contract-2.7.0/p-temp-raw", "generation-contract-2.7.0/x-coefficient",
                                 "generation-contract-2.7.0/x-temp", "generation-contract-2.7.0/x-temp-int", "generation-contract-2.7.0/x-temp-int-exact",
                                 "compare-2.7.0/b-temp", "compare-2.7.0/b-temp-int", "compare-2.7.0/b-temp-unknown-fit"})


def flow(nodes, sources, schema="2.17.0"):
    """value_flow over one synthetic graph whose last node is the result."""
    g = {"kind": "value-graph", "schemaVersion": schema, "id": "g", "version": "1", "equipmentInstanceId": "e", "nodes": nodes}
    return c211.value_flow({("g", "1"): g}, {(s["id"], "1"): dict(s, version="1") for s in sources}, ("g", "1"), nodes[-1]["nodeId"])


K = lambda c: {"status": "known", "code": c}
def s(sid, vt="Int16", unit=K("1"), stage="raw", **extra): return {"id": sid, "rawRepresentation": {"mode": "bytes", "valueType": vt}, "unit": unit, "inputStage": stage, **extra}
def n(nid, op, inputs, vt="Decimal", unit=K("1"), **extra): return {"nodeId": nid, "op": op, "inputs": inputs, "valueType": vt, "unit": unit, **extra}
def S(sid): return {"kind": "source", "sourceRef": {"id": sid, "version": "1"}}
def N(nid): return {"kind": "node", "nodeId": nid}


class FlowRules(unittest.TestCase):
    def code(self, *args, **kw):
        with self.assertRaises(ii.Violation) as e: flow(*args, **kw)
        self.assertEqual(e.exception.code, "editor.graph-flow-invalid"); return str(e.exception).rsplit(":", 1)[1]

    def test_linear_keeps_the_unit(self):
        self.assertEqual(flow([n("x", "linear", {"value": S("a")}, unit=K("Cel"), factor="0.1", offset="0")], [s("a", unit=K("Cel"))])["unit"], K("Cel"))
        self.assertEqual(self.code([n("x", "linear", {"value": S("a")}, unit=K("Cel"), factor="0.1", offset="0")], [s("a")]), "graph.output-unit")

    def test_only_unit_convert_changes_the_unit(self):
        self.assertEqual(flow([n("x", "unit-convert", {"value": S("a")}, unit=K("Cel"), **{"from": "K", "to": "Cel"})], [s("a", unit=K("K"))])["unit"], K("Cel"))
        self.assertEqual(self.code([n("x", "unit-convert", {"value": S("a")}, unit=K("Cel"), **{"from": "1", "to": "Cel"})], [s("a")]), "graph.input-unit")

    def test_scale_applied_to_an_engineered_input(self):
        self.assertEqual(self.code([n("x", "linear", {"value": S("a")}, factor="2", offset="0")], [s("a", stage="already-engineered")]), "mapping.double-transform")
        self.assertEqual(flow([n("x", "linear", {"value": S("a")}, factor="1", offset="0")], [s("a", stage="already-engineered")])["stage"], "derived")

    def test_words(self):
        w = lambda: (s("lo", "UInt16", {"status": "not-applicable"}), s("hi", "UInt16", {"status": "not-applicable"}))
        node = [n("x", "decode-u32-words", {"low": S("lo"), "high": S("hi")}, vt="UInt32")]
        self.assertEqual(flow(node, list(w()))["type"], "UInt32")
        lo, hi = w(); self.assertEqual(self.code(node, [dict(lo, inputStage="already-engineered"), hi]), "graph.input-type")
        self.assertEqual(self.code(node, [dict(lo, unit=K("1")), hi]), "graph.input-type")
        self.assertEqual(self.code(node, [dict(lo, rawRepresentation={"mode": "bytes", "valueType": "Int16"}), hi]), "graph.input-type")

    def test_array_element(self):
        arr = s("a", "UInt16", fixedArray={"shape": [4], "lowerBounds": [1], "strides": [1], "strideUnit": "word16", "range": {"start": 800, "endExclusive": 804}},
                access={"kind": "device-register", "addressIndex": 800, "addressUnit": "word16", "wordCount": 1, "bitOffset": None})
        arr["rawRepresentation"].update(byteOrder="little", wordOrder="low-first")
        el = lambda i, vt="UInt16": [n("x", "array-element", {"value": S("a")}, vt=vt, indices=i)]
        self.assertEqual(flow(el([4]), [arr])["type"], "UInt16")
        self.assertEqual(self.code(el([0]), [arr]), "array.index"); self.assertEqual(self.code(el([5]), [arr]), "array.index")
        self.assertEqual(self.code(el([1, 1]), [arr]), "array.index"); self.assertEqual(self.code(el([2], "Int16"), [arr]), "graph.output-type")
        self.assertEqual(self.code(el([2]), [s("a", "UInt16")]), "array.input-type")

    def test_arithmetic(self):
        add = lambda unit="1", vt="Decimal": [n("x", "add", {"left": S("a"), "right": S("b")}, vt=vt, unit=K(unit))]
        self.assertEqual(flow(add(), [s("a"), s("b")])["unit"], K("1"))
        self.assertEqual(self.code(add(), [s("a"), s("b")], schema="2.4.0"), "arithmetic.schema-version")
        self.assertEqual(self.code(add(vt="Double"), [s("a"), s("b")]), "graph.output-type")
        self.assertEqual(self.code(add("kPa"), [s("a", unit=K("kPa")), s("b")]), "graph.input-unit")
        self.assertEqual(self.code(add("kPa"), [s("a"), s("b")]), "graph.output-unit")

    def test_subtract_sqrt_clamp_identity(self):
        sub = [n("x", "subtract", {"left": S("a"), "right": S("b")}, unit=K("Cel"))]
        self.assertEqual(self.code(sub, [s("a", unit=K("Cel")), s("b", unit=K("Cel"))]), "graph.input-unit")
        self.assertEqual(self.code([n("x", "sqrt", {"value": S("a")}, unit=K("kPa"), precision=34, rounding="half-even")], [s("a", unit=K("kPa"))]), "graph.input-unit")
        self.assertEqual(self.code([n("x", "sqrt", {"value": S("a")}, precision=12, rounding="half-even")], [s("a")]), "value.sqrt-policy")
        self.assertEqual(self.code([n("x", "clamp", {"value": S("a")}, low="5", high="1")], [s("a")]), "graph.clamp-range")
        self.assertEqual(self.code([n("x", "identity", {"value": S("a")}, vt="Int16", unit=K("kPa"))], [s("a")]), "graph.output-type")

    def test_a_node_input_is_followed(self):
        nodes = [n("y", "linear", {"value": S("a")}, unit=K("Cel"), factor="0.1", offset="0"), n("x", "clamp", {"value": N("y")}, unit=K("1"), low="0", high="1")]
        self.assertTrue(self.code(nodes, [s("a")]).startswith("graph.output-unit"))
        with self.assertRaises(ii.Violation) as e: flow(nodes, [s("a")])
        self.assertIn("g:y:", str(e.exception))


class Boundaries(unittest.TestCase):
    def test_selectors_stay_refused(self):
        self.assertNotIn("bounded-selector", c211.OPS)
        self.assertEqual(c211.OPS - c24.OPS, {"decode-u32-words", "array-element"})

    def test_versions_do_not_cross(self):
        args = inputs(CASE["recipe-a"])
        with self.assertRaises(ii.Violation) as e: c27.check_generation_contract_27(*args)
        self.assertEqual(e.exception.code, "contract.version-unsupported")
        old = R/"fixtures/solution-intake/structure-2.7.0"
        with self.assertRaises(ii.Violation) as e: c211.check_generation_contract_211(ii.load(old/"valid/total.json"), *args[1:])
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_the_general_intake_check_refuses_the_version(self):
        with self.assertRaises(ii.Violation): ii.check(ii.load(F/CASE["count"]["contract"]))

    def test_a_solution_tag_entry_carries_no_address_decision(self):
        old = R/"fixtures/solution-intake/structure-2.7.0"
        self.assertTrue(all(c211.is_plc(json.loads((F/"wire"/e["file"]).read_text(encoding="utf-8")))
                            for e in json.loads((F/"wire/manifest.json").read_text(encoding="utf-8")) if e["kind"] == "source-definition"))
        self.assertFalse(c211.is_plc(json.loads((old/"wire/source-total.json").read_text(encoding="utf-8"))))

    def test_word_declarations(self):
        e = refused("count", lambda b: b["structure"]["words"].append(dict(b["structure"]["words"][0])))
        self.assertEqual((e.code, str(e)), ("editor.word-role-mismatch", "editor.word-role-mismatch at n.r-low"))
        e = refused("count", lambda b: b["structure"]["words"].append({"nativeNodeId": "n.r-count", "role": "low", "decisionRef": b["structure"]["words"][0]["decisionRef"]}))
        self.assertEqual(e.code, "editor.word-role-mismatch")
        e = refused("count", lambda b: b["structure"]["words"][0].update(decisionRef=b["structure"]["words"][1]["decisionRef"]))
        self.assertEqual(e.code, "editor.decision-endpoint-mismatch")

    def test_array_declarations(self):
        e = refused("slot-2", lambda b: b["structure"]["arrayElements"].append(dict(b["structure"]["arrayElements"][0], indices=[3])))
        self.assertEqual(str(e), "editor.array-index-mismatch at n.r-arr-e2")
        e = refused("slot-2", lambda b: b["structure"]["arrayElements"][0].update(sourceId="syn-g211-a"))
        self.assertEqual(e.code, "editor.array-index-mismatch")

    def test_a_plc_node_outside_the_closure(self):
        self.assertEqual(str(refused("count", lambda b: b["inputBindings"][1].update(nativeNodeId="n.r-obj-a"))), "editor.input-outside-closure at n.r-obj-a")

    def test_a_declared_word_must_feed_a_decode_node(self):
        e = refused("slot-2", lambda b: b["structure"]["words"].append({"nativeNodeId": "n.r-arr", "role": "low", "decisionRef": b["inputBindings"][0]["addressDecisionRef"]}))
        self.assertEqual(str(e), "editor.word-role-mismatch at n.r-arr")

    def with_wire(self, name, docs, change):
        """The case with extra or replaced wire documents and its contract changed; returns the refusal."""
        import generate_generation_contracts_211 as g
        args = list(inputs(CASE[name])); w = dict(args[6])
        for doc in docs: w[(doc["kind"], doc["id"], doc["version"])] = g.raw(doc)
        d = copy.deepcopy(args[0]); change(d["body"], g); d.pop("digest"); d["digest"] = ii.digest(d); args[0] = d; args[6] = w
        with self.assertRaises(ii.Violation) as e: c211.check_generation_contract_211(*args)
        return e.exception

    def test_a_structure_node_carried_by_another_op_is_refused(self):
        import generate_generation_contracts_211 as g
        graph = g.graph("count-linear", [g.gnode("words", "decode-u32-words", {"low": g.src("low"), "high": g.src("high")}, vt="UInt32"),
                                         g.gnode("count", "linear", {"value": {"kind": "node", "nodeId": "words"}}, factor="1", offset="0")])
        ms = copy.deepcopy(g.MAPPING_SET); ms["mappings"].append(g.mapping("count-linear", {"kind": "graph", "graphRef": {"id": graph["id"], "version": "1.0.0"}, "nodeId": "count"}, g.P_COUNT))

        def change(b, g):
            b["assembly"].update(graphs=[g.wpin(graph)], mappingSet=g.wpin(ms), mappingId="count-linear")
            for a in b["nodeAccounts"]:
                if a.get("graphNodes"): a["graphNodes"] = [{"graphId": graph["id"], "nodeId": "count"}]
        self.assertEqual(str(self.with_wire("count", [graph, ms], change)), "editor.node-account-invalid at n.r-join")

    def test_a_solution_tag_entry_with_an_address_decision_is_refused(self):
        import generate_generation_contracts_211 as g
        src = __import__("generate_generation_contracts_23").source("syn-g211-a", "Press2.Recipe.A", "Int32", g.KNOWN("1"), stage="already-engineered", eq=g.EQ)
        src["access"].update(solutionName=g.NAME, solutionVersion="1")
        e = self.with_wire("recipe-a", [src], lambda b, g: b["assembly"].update(sources=[g.wpin(src)]))
        self.assertEqual(str(e), "editor.input-bindings-mismatch at syn-g211-a")

    def test_an_unrepresented_join_is_unsupported(self):
        args = list(inputs(CASE["count"])); d = copy.deepcopy(args[0]); j = next(a for a in d["body"]["nodeAccounts"] if a["nodeId"] == "n.r-join")
        for k in ("graphNodes", "decisionRef"): j.pop(k)
        j.update(account="not-represented", reason="left out"); d["body"]["interpretationLoss"] = "unsupported"; d.pop("digest"); d["digest"] = ii.digest(d); args[0] = d
        r = c211.check_generation_contract_211(*args)
        self.assertEqual(r["representation"]["status"], "unsupported"); self.assertIn("structure-not-represented:n.r-join", r["representation"]["reasons"])


if __name__ == "__main__":
    unittest.main()
