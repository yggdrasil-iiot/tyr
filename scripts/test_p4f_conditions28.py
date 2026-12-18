"""P4-F stage C (C1a): editor 2.8.0 condition rules (fixtures/solution-intake/condition-rule-2.8.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. A condition
rule is evaluated only in Tyr's virtual preview: it is not a wire document, nothing adopts or submits it, and a failing
input is never replaced by a default. Fixtures are synthetic and imply no product support."""
import builtins, copy, itertools, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_conditions_28 as c28, interpretation_intake as ii

F = R/"fixtures/solution-intake/condition-rule-2.8.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))
AT = "2026-12-18T00:00:01.000Z"; OBS = "2026-12-18T00:00:00.800Z"


def judge(doc):
    try: return c28.check(doc)
    except ii.Violation as e: return {"code": e.code}


def valid(name): return ii.load(F/"valid"/f"{name}.json")
def restamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def sample(v, quality="good", obs=OBS): return {"value": v, "quality": quality, "observedAt": obs}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_condition_rules_28 as g
        for rel, text in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_text(encoding="utf-8"), text)

    def test_every_case_has_an_oracle_entry(self):
        self.assertEqual(sorted(x["id"] for x in CASES["checks"]), sorted(ORACLE["checks"]))
        self.assertEqual(sorted(x["id"] for x in CASES["evaluations"]), sorted(ORACLE["evaluations"]))


class Oracle(unittest.TestCase):
    def test_checks_match_the_oracle(self):
        for x in CASES["checks"]:
            with self.subTest(x["id"]): self.assertEqual(judge(ii.load(F/x["document"])), ORACLE["checks"][x["id"]])

    def test_evaluations_match_the_oracle(self):
        for x in CASES["evaluations"]:
            with self.subTest(x["id"]): self.assertEqual(c28.evaluate(ii.load(F/x["rule"]), x["case"]), ORACLE["evaluations"][x["id"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for x in CASES["checks"]:
            if "code" in ORACLE["checks"][x["id"]]:
                with self.subTest(x["id"]), self.assertRaises(ii.Violation): c28.check(ii.load(F/x["document"]))


class Boundaries(unittest.TestCase):
    def test_no_wire_or_intake_entry_takes_a_condition_rule(self):
        # Not a wire document and not an intake kind: the general check refuses it by kind.
        with self.assertRaises(ii.Violation) as e: ii.check(valid("op-state-lazy"))
        self.assertEqual(e.exception.code, "contract.kind-unknown")
        for p in (R/"backend").glob("*.py"):
            if p.name not in ("interpretation_conditions_28.py", "interpretation_intake.py", "interpretation_templates_214.py"):
                with self.subTest(p.name): self.assertNotIn("condition-rule", p.read_text(encoding="utf-8"))

    def test_a_failing_input_is_never_replaced(self):
        # Every way an input can fail, on every input of every rule: blocked or a value computed without it; never a fallback.
        bad = {"missing": None, "bad": "bad", "stale": "2026-12-17T23:59:59.000Z", "future": "2026-12-18T00:00:02.000Z"}
        good = {"Boolean": True, "Int32": 7, "Double": "1.5", "String": "auto"}
        for name in ("op-state-lazy", "op-state-eager", "op-state-frame", "threshold", "count-band", "not-or"):
            doc = valid(name); types = {x["name"]: x["type"] for x in doc["body"]["inputs"]}
            for target, (how, v) in itertools.product(types, bad.items()):
                inputs = {n: sample(good[t]) for n, t in types.items()}
                if how == "missing": del inputs[target]
                elif how == "bad": inputs[target]["quality"] = "bad"
                else: inputs[target]["observedAt"] = v
                r = c28.evaluate(doc, {"evaluatedAt": AT, "inputs": inputs})
                with self.subTest(name=name, target=target, how=how):
                    if r["status"] == "blocked": self.assertIn(target, r["evaluated"]); self.assertIsNone(r["value"])
                    else: self.assertNotIn(target, r["evaluated"])

    def test_lazy_and_eager_agree_when_every_input_is_valid(self):
        lazy, eager = valid("op-state-lazy"), valid("op-state-eager")
        for a, b in itertools.product((True, False), repeat=2):
            case = {"evaluatedAt": AT, "inputs": {"alarmActive": sample(a), "running": sample(b)}}
            l, e = c28.evaluate(lazy, case), c28.evaluate(eager, case)
            with self.subTest(alarm=a, running=b):
                self.assertEqual((l["value"], l["branch"]), (e["value"], e["branch"]))
                self.assertLessEqual(set(l["evaluated"]), set(e["evaluated"]))

    def test_node_and_input_order_do_not_change_the_result(self):
        rng = random.Random(28)
        for x in CASES["evaluations"]:
            doc = ii.load(F/x["rule"]); want = c28.evaluate(doc, x["case"])
            for _ in range(3):
                d = copy.deepcopy(doc); rng.shuffle(d["body"]["nodes"]); rng.shuffle(d["body"]["inputs"]); restamp(d)
                with self.subTest(x["id"]): self.assertEqual(c28.check(d), c28.check(doc)); self.assertEqual(c28.evaluate(d, x["case"]), want)

    def test_evaluation_changes_neither_rule_nor_case_and_reads_no_file(self):
        docs = {x["rule"]: ii.load(F/x["rule"]) for x in CASES["evaluations"]}
        before = copy.deepcopy((docs, CASES["evaluations"]))
        def refuse(*a, **k): raise AssertionError("file access during evaluation")
        with patch.object(builtins, "open", refuse):
            for x in CASES["evaluations"]: c28.evaluate(docs[x["rule"]], x["case"])
        self.assertEqual((docs, CASES["evaluations"]), before)

    def test_double_compares_as_an_exact_decimal(self):
        doc = valid("threshold")
        for t, lim, want in (("0.30000000000000001", "0.3", "HIGH"), ("0.3", "0.30", "NORMAL"), ("-0", "0", "NORMAL"),
                             ("9.5", "10.0", "NORMAL"), ("10", "9.5", "HIGH")):  # the last two differ from a text comparison
            case = {"evaluatedAt": AT, "inputs": {"temperature": sample(t), "limit": sample(lim), "mode": sample("auto")}}
            with self.subTest(t): self.assertEqual(c28.evaluate(doc, case)["value"], want)

    def test_a_then_not_chosen_is_never_read(self):
        # Two branches whose then reads an input: only the chosen one is checked, so a bad input elsewhere changes nothing.
        doc = valid("op-state-lazy"); b = doc["body"]
        b["inputs"] += [{"name": "faultCode", "type": "Int32"}, {"name": "runCode", "type": "Int32"}]
        b["nodes"] += [{"id": "in-fault", "op": "input", "input": "faultCode"}, {"id": "in-run-code", "op": "input", "input": "runCode"}]
        b["branches"] = [{"when": "in-alarm", "then": "in-fault"}, {"when": "in-running", "then": "in-run-code"}]
        b["nodes"] = [n for n in b["nodes"] if n["id"] not in ("c-fault", "c-run")]; restamp(doc); c28.check(doc)
        case = {"evaluatedAt": AT, "inputs": {"alarmActive": sample(False), "running": sample(True), "faultCode": sample(9, quality="bad"), "runCode": sample(1)}}
        self.assertEqual(c28.evaluate(doc, case), {"status": "value", "value": 1, "type": "Int32", "branch": 1,
                                                   "evaluated": ["alarmActive", "runCode", "running"], "reasons": []})

    def test_an_input_exactly_max_age_old_is_valid(self):
        edge, past = "2026-12-18T00:00:00.000Z", "2026-12-17T23:59:59.999Z"  # 1000 ms and 1001 ms before evaluatedAt
        doc = valid("count-band")
        self.assertEqual(c28.evaluate(doc, {"evaluatedAt": AT, "inputs": {"count": sample(5, obs=edge)}})["value"], 5)
        self.assertEqual(c28.evaluate(doc, {"evaluatedAt": AT, "inputs": {"count": sample(5, obs=past)}})["reasons"], ["input-stale:count"])

    def test_a_boolean_is_not_an_int32(self):
        case = {"evaluatedAt": AT, "inputs": {"count": sample(True)}}
        self.assertEqual(c28.evaluate(valid("count-band"), case)["reasons"], ["input-type:count"])


if __name__ == "__main__": unittest.main()
