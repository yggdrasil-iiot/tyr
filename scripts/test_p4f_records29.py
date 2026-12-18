"""P4-F stage C (C1b): editor 2.9.0 record contexts (fixtures/solution-intake/record-context-2.9.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the checker. A record context
is evaluated only in Tyr's virtual preview: it is not a wire document, nothing adopts or submits it, no row is chosen
implicitly and a failing field, binding or scope fact is never replaced by a default. Fixtures are synthetic and imply no
product support or database."""
import builtins, copy, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_records_29 as r29, interpretation_intake as ii

F = R/"fixtures/solution-intake/record-context-2.9.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))
AT = "2026-12-18T00:00:01.000Z"; CAP = "2026-12-18T00:00:00.800Z"


def judge(doc):
    try: return r29.check(doc)
    except ii.Violation as e: return {"code": e.code}


def valid(name): return ii.load(F/"valid"/f"{name}.json")
def restamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def row(wo="WO-100", eq="EQ-01", product="PRODUCT-A", rejected=10): return {"workOrderId": wo, "equipmentId": eq, "productCode": product, "rejectedCount": rejected}


def case(rows, key="WO-100", bindings=None, declarations=None, cap=CAP):
    return {"evaluatedAt": AT, "result": {"capturedAt": cap, "quality": "good", "rows": rows}, "key": {"workOrderId": key},
            "bindings": {"equipmentIdentity": "EQ-01"} if bindings is None else bindings,
            "declarations": {"counter-scope": "confirmed"} if declarations is None else declarations}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_record_contexts_29 as g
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
            with self.subTest(x["id"]): self.assertEqual(r29.evaluate(ii.load(F/x["context"]), x["case"]), ORACLE["evaluations"][x["id"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for x in CASES["checks"]:
            if "code" in ORACLE["checks"][x["id"]]:
                with self.subTest(x["id"]), self.assertRaises(ii.Violation): r29.check(ii.load(F/x["document"]))


class Boundaries(unittest.TestCase):
    def test_no_wire_or_intake_entry_takes_a_record_context(self):
        # Not a wire document and not an intake kind: the general check refuses it by kind.
        with self.assertRaises(ii.Violation) as e: ii.check(valid("work-order"))
        self.assertEqual(e.exception.code, "contract.kind-unknown")
        for p in (R/"backend").glob("*.py"):
            if p.name not in ("interpretation_records_29.py", "interpretation_intake.py", "interpretation_templates_214.py"):
                with self.subTest(p.name): self.assertNotIn("record-context", p.read_text(encoding="utf-8"))

    def test_no_row_is_chosen_implicitly(self):
        # Whatever the row order, two matching rows block and one matching row is found at its own index.
        two = [{"plant": "P1", "orderNo": "100", "quantity": 5}, {"plant": "P2", "orderNo": "100", "quantity": 7}]
        doc = valid("plant-orders")
        for rows in (two, two[::-1]):
            c = {"evaluatedAt": AT, "result": {"capturedAt": CAP, "quality": "good", "rows": rows}, "key": {"orderNo": "100"}, "bindings": {}, "declarations": {}}
            with self.subTest(rows=rows): self.assertEqual(r29.evaluate(doc, c)["reasons"], ["select-many"])
        rows = [row("WO-101"), row("WO-102"), row()]
        got = r29.evaluate(valid("work-order"), case(rows))
        self.assertEqual((got["row"], got["record"]), (2, row()))

    def test_a_failing_field_is_never_replaced(self):
        # Every way a field can fail, on every field of the selected row: blocked at the input stage, never a value.
        doc = valid("work-order")
        for f in row():
            for how, change in (("null", lambda r: r.__setitem__(f, None)), ("missing", lambda r: r.pop(f)),
                                ("type", lambda r: r.__setitem__(f, 1.5))):
                r = row(); change(r)
                got = r29.evaluate(doc, case([r]))
                with self.subTest(field=f, how=how):
                    self.assertEqual((got["status"], got["stage"], got["record"]), ("blocked", "input", None))
                    self.assertTrue(any(x.endswith(":" + f) for x in got["reasons"]))

    def test_a_scope_fact_is_never_assumed(self):
        doc = valid("work-order")
        for decl, want in (({}, "scope-unconfirmed:counter-scope"), ({"counter-scope": "unknown"}, "scope-unconfirmed:counter-scope"),
                           ({"counter-scope": "disputed"}, "scope-disputed:counter-scope"), ({"counter-scope": "yes"}, "scope-unconfirmed:counter-scope")):
            with self.subTest(decl=decl): self.assertEqual(r29.evaluate(doc, case([row()], declarations=decl))["reasons"], [want])

    def test_business_rule_constants_come_from_the_document(self):
        got = r29.evaluate(valid("work-order"), case([row()]))
        self.assertEqual(got["constants"], {"equipmentIdentity": {"role": "identity", "value": "EQ-01"}, "stopCode": {"role": "business-rule", "value": 0},
                                            "runCode": {"role": "business-rule", "value": 1}, "faultCode": {"role": "business-rule", "value": 2}})
        self.assertEqual(r29.evaluate(valid("work-order"), case([row()], bindings={"equipmentIdentity": "EQ-01", "faultCode": 9})),
                         {"status": "refused", "code": "case.binding-fixed"})

    def test_calibration_range_is_exact_and_inclusive(self):
        doc = valid("calibrated")
        for v, ok in (("0.5", True), ("0.50", True), ("2.0", True), ("2.000", True), ("0.49", False), ("2.0000001", False), ("10", False), ("1.9", True)):
            c = {"evaluatedAt": AT, "result": {"capturedAt": CAP, "quality": "good", "rows": [{"lineId": "L1", "rawCount": 1, "note": None}]},
                 "key": {"lineId": "L1"}, "bindings": {"lineIdentity": "L1", "scaleFactor": v}, "declarations": {}}
            with self.subTest(v): self.assertEqual(r29.evaluate(doc, c)["status"], "value" if ok else "blocked")

    def test_a_result_exactly_max_age_old_is_valid(self):
        doc = valid("work-order")
        self.assertEqual(r29.evaluate(doc, case([row()], cap="2026-12-18T00:00:00.000Z"))["status"], "value")
        self.assertEqual(r29.evaluate(doc, case([row()], cap="2026-12-17T23:59:59.999Z"))["reasons"], ["result-stale"])

    def test_a_boolean_is_not_an_int32(self):
        self.assertEqual(r29.evaluate(valid("work-order"), case([row(rejected=True)]))["reasons"], ["row-type:0:rejectedCount"])

    def test_field_and_constant_order_do_not_change_the_result(self):
        rng = random.Random(29)
        for x in CASES["evaluations"]:
            doc = ii.load(F/x["context"]); want = r29.evaluate(doc, x["case"])
            for _ in range(3):
                d = copy.deepcopy(doc); b = d["body"]
                for k in ("fields", "constants", "scope"): rng.shuffle(b[k])
                restamp(d)
                with self.subTest(x["id"]): self.assertEqual(r29.check(d), r29.check(doc)); self.assertEqual(r29.evaluate(d, x["case"]), want)

    def test_evaluation_changes_neither_context_nor_case_and_reads_no_file(self):
        docs = {x["context"]: ii.load(F/x["context"]) for x in CASES["evaluations"]}
        before = copy.deepcopy((docs, CASES["evaluations"]))
        def refuse(*a, **k): raise AssertionError("file access during evaluation")
        with patch.object(builtins, "open", refuse):
            for x in CASES["evaluations"]: r29.evaluate(docs[x["context"]], x["case"])
        self.assertEqual((docs, CASES["evaluations"]), before)


if __name__ == "__main__": unittest.main()
