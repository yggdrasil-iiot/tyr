"""P4-F stage C (C3a): editor 2.14.0 object templates (fixtures/solution-intake/object-template-2.14.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the implementation. An object
template is a Tyr-written template tested on synthetic virtual inputs: it is not a wire document, nothing adopts or
submits it, the record context and condition rules are evaluated as they are, and a failing input is never replaced by a
default. Fixtures are synthetic and imply no product support or database."""
import builtins, copy, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_templates_214 as t, interpretation_records_29 as r29, interpretation_conditions_28 as c28, interpretation_intake as ii

F = R/"fixtures/solution-intake/object-template-2.14.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))
PARTS = {(d["kind"], d["id"], d["version"]): d for d in (ii.load(p) for p in sorted((F/"parts").glob("*.json")))}
EVALS = {x["id"]: x for x in CASES["evaluations"]}


def judge(doc, parts=PARTS):
    try: return t.check(doc, parts)
    except ii.Violation as e: return {"code": e.code}


def load(rel): return ii.load(F/rel)
def restamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def run(cid, change=None, doc=None):
    x = copy.deepcopy(EVALS[cid]); (change or (lambda c: None))(x["case"])
    return t.evaluate(doc or load(x["template"]), PARTS, x["case"])


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_object_templates_214 as g
        for rel, text in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_text(encoding="utf-8"), text)

    def test_every_case_has_an_oracle_entry(self):
        for k in ("checks", "evaluations", "comparisons"):
            with self.subTest(k): self.assertEqual(sorted(x["id"] for x in CASES[k]), sorted(ORACLE[k]))

    def test_pinned_parts_are_the_earlier_fixtures(self):
        # The MES template pins the C1b work-order context and the C1a lazy rule as they were merged.
        self.assertEqual(load("parts/orders-a.json"), ii.load(R/"fixtures/solution-intake/record-context-2.9.0/valid/work-order.json"))
        self.assertEqual(load("parts/state-a.json"), ii.load(R/"fixtures/solution-intake/condition-rule-2.8.0/valid/op-state-lazy.json"))


class Oracle(unittest.TestCase):
    def test_checks_match_the_oracle(self):
        for x in CASES["checks"]:
            with self.subTest(x["id"]): self.assertEqual(judge(load(x["document"])), ORACLE["checks"][x["id"]])

    def test_evaluations_match_the_oracle(self):
        for x in CASES["evaluations"]:
            with self.subTest(x["id"]): self.assertEqual(t.evaluate(load(x["template"]), PARTS, x["case"]), ORACLE["evaluations"][x["id"]])

    def test_comparisons_match_the_oracle(self):
        for x in CASES["comparisons"]:
            with self.subTest(x["id"]): self.assertEqual(t.same_definition(load(x["a"]), load(x["b"]), PARTS, x["rename"]), ORACLE["comparisons"][x["id"]])

    def test_a_refusal_is_a_violation_not_a_crash(self):
        for x in CASES["checks"]:
            if "code" in ORACLE["checks"][x["id"]]:
                with self.subTest(x["id"]), self.assertRaises(ii.Violation): t.check(load(x["document"]), PARTS)


class Boundaries(unittest.TestCase):
    def test_no_wire_or_intake_entry_takes_a_template(self):
        with self.assertRaises(ii.Violation) as e: ii.check(load("valid/mes-a.json"))
        self.assertEqual(e.exception.code, "contract.kind-unknown")
        for p in (R/"backend").glob("*.py"):
            if p.name not in ("interpretation_templates_214.py", "interpretation_intake.py"):
                with self.subTest(p.name): self.assertNotIn("object-template", p.read_text(encoding="utf-8"))

    def test_record_and_rule_are_evaluated_as_they_are(self):
        # The template adds nothing to the 2.9.0 and 2.8.0 results it uses.
        with patch.object(r29, "evaluate", wraps=r29.evaluate) as rec, patch.object(c28, "evaluate", wraps=c28.evaluate) as cond:
            out = run("normal")
        self.assertEqual(rec.call_count, 1); self.assertEqual(cond.call_count, 1)
        c = EVALS["normal"]["case"]
        direct = r29.evaluate(load("parts/orders-a.json"), dict(c["record"], evaluatedAt=c["evaluatedAt"]))
        self.assertEqual([out["object"][m] for m in ("workOrderId", "productCode")], [direct["record"][f] for f in ("workOrderId", "productCode")])
        self.assertEqual(out["object"]["equipmentId"], direct["constants"]["equipmentIdentity"]["value"])
        rule = c28.evaluate(load("parts/state-a.json"), {"evaluatedAt": c["evaluatedAt"], "inputs": {k: c["slots"][k] for k in ("alarmActive", "running")}})
        self.assertEqual(out["object"]["operationState"], rule["value"])

    def test_a_pin_must_name_its_part_exactly(self):
        for key in ("kind", "contractVersion", "id", "version", "digest"):
            d = load("valid/mes-a.json"); pin = d["body"]["record"]["context"]
            pin[key] = {"kind": "condition-rule", "contractVersion": "2.8.0", "id": "syn-r29.other", "version": "9.9.9", "digest": "f" * 64}[key]
            with self.subTest(key): self.assertIn(judge(restamp(d))["code"], ("template.pin-mismatch", "contract.schema"))
        self.assertEqual(judge(load("valid/mes-a.json"), {}), {"code": "template.pin-mismatch"})

    def test_lifetime_and_declared_state_are_refused(self):
        for scope, code in (("lifetime", "template.stateful-unsupported"), ("instant", None), ("unknown", None), ("work-order", None)):
            d = load("valid/mes-a.json"); d["body"]["slots"][0]["scope"] = scope
            with self.subTest(scope): self.assertEqual(judge(restamp(d)).get("code"), code)
        for feature in ("previous-value", "counter-baseline", "counter-reset", "dynamic-key", "cross-field-compare", "product-script"):
            d = load("valid/mes-a.json"); d["body"]["unsupported"] = [{"feature": feature, "reason": "needed"}]
            with self.subTest(feature): self.assertEqual(judge(restamp(d)), {"code": "template.stateful-unsupported"})

    def test_sources_are_counted_apart(self):
        d = load("valid/mes-a.json"); d["body"]["facts"] = [dict(f, source="synthetic") for f in d["body"]["facts"]]
        self.assertEqual(judge(restamp(d))["sources"], {"mimir-fact": 0, "reviewer-declaration": 0, "synthetic": 6, "product-unverified": 0})


class Rules(unittest.TestCase):
    def test_no_failed_input_is_replaced(self):
        for cid in ("alarm-missing", "alarm-bad", "order-none", "order-null-field", "rejected-above-completed", "completed-above-uint16", "several-failures"):
            out = run(cid)
            with self.subTest(cid): self.assertEqual((out["status"], out["object"]), ("blocked", None))

    def test_one_failure_does_not_hide_another(self):
        reasons = run("several-failures")["reasons"]
        self.assertEqual([r.split(":")[0] for r in reasons], ["condition", "record", "slot-missing"])

    def test_good_count_boundaries(self):
        def count(completed, rejected):
            def ch(c):
                c["slots"]["completedCount"]["value"] = completed; c["record"]["result"]["rows"][0]["rejectedCount"] = rejected
            return run("normal", ch)
        self.assertEqual(count(10, 10)["object"]["goodCount"], 0)
        self.assertEqual(count(65535, 0)["object"]["goodCount"], 65535)
        self.assertEqual(count(10, 11)["reasons"], ["count-range:goodCount"])
        self.assertEqual(count(-1, 0)["reasons"], ["slot-type:completedCount"])
        self.assertEqual(count(True, 0)["reasons"], ["slot-type:completedCount"])
        self.assertEqual(count(1.5, 0)["reasons"], ["slot-type:completedCount"])

    def test_alarm_wins_and_lazy_reads(self):
        def state(alarm, running):
            return run("normal", lambda c: c["slots"].update(alarmActive={"value": alarm, "quality": "good", "observedAt": c["slots"]["alarmActive"]["observedAt"]},
                                                             running={"value": running, "quality": "good", "observedAt": c["slots"]["running"]["observedAt"]}))["object"]["operationState"]
        self.assertEqual([state(a, r) for a, r in ((True, True), (True, False), (False, True), (False, False))], [2, 2, 1, 0])
        self.assertEqual(run("alarm-wins-run-bad")["object"]["operationState"], 2)
        self.assertEqual(run("run-bad")["reasons"], ["condition:opState:input-bad:running"])

    def test_frame_counts_only_what_was_read(self):
        self.assertEqual(run("frame-skew-unread-slot")["status"], "value")
        self.assertIn("frame-skew-exceeded", run("frame-skew-read-slot")["reasons"])
        self.assertEqual(run("frame-edge")["status"], "value")
        self.assertEqual(run("frame-skew")["reasons"], ["frame-skew-exceeded"])

    def test_meaning_is_never_assumed(self):
        out = run("normal", lambda c: c.update(meaning={}))
        self.assertEqual(out["reasons"], sorted("meaning-unconfirmed:" + m for m in ("equipmentId", "workOrderId", "productCode", "goodCount", "operationState")))

    def test_other_product_gives_the_same_object(self):
        self.assertEqual(run("other-product-normal")["object"], run("normal")["object"])

    def test_comparison_is_symmetric_and_ignores_free_text(self):
        a, b = load("valid/mes-a.json"), load("valid/mes-b.json"); rename = CASES["comparisons"][0]["rename"]
        back = {v: k for k, v in rename.items()}
        self.assertEqual(t.same_definition(b, a, PARTS, back), "same")
        a["body"]["facts"][0]["statement"] = "reworded"; a["body"]["members"][0]["meaning"] = "reworded"; a["body"]["slots"][1]["role"] = "reworded"
        self.assertEqual(t.same_definition(restamp(a), b, PARTS, rename), "same")
        a["body"]["frame"]["maxSkewMs"] = 400
        self.assertEqual(t.same_definition(restamp(a), b, PARTS, rename), "different")

    def test_comparison_reads_the_pinned_record_context(self):
        # Another product's context with a longer age limit is another definition, though the template text is equal.
        orders = load("parts/orders-b.json"); orders["id"] = "syn-t214.orders-b-slow"; orders["body"]["time"]["maxAgeMs"] = 2000; restamp(orders)
        parts = dict(PARTS) | {(orders["kind"], orders["id"], orders["version"]): orders}
        b = load("valid/mes-b.json"); b["body"]["record"]["context"] = {k: orders[k] for k in ("kind", "contractVersion", "id", "version", "digest")}
        self.assertEqual(t.same_definition(load("valid/mes-a.json"), restamp(b), parts, CASES["comparisons"][0]["rename"]), "different")

    def test_check_and_evaluation_change_nothing_and_read_no_file(self):
        doc = load("valid/mes-a.json"); x = copy.deepcopy(EVALS["several-failures"]); before = (copy.deepcopy(doc), copy.deepcopy(x), copy.deepcopy(PARTS))
        with patch.object(builtins, "open", side_effect=AssertionError("file read")), patch.object(Path, "read_text", side_effect=AssertionError("file read")):
            t.check(doc, PARTS); t.evaluate(doc, PARTS, x["case"]); t.same_definition(doc, doc, PARTS, {})
        self.assertEqual((doc, x, PARTS), before)

    def test_order_of_slots_and_facts_does_not_matter(self):
        d = load("valid/mes-a.json"); d["body"]["slots"].reverse(); d["body"]["facts"].reverse(); restamp(d)
        for cid in ("normal", "several-failures", "frame-skew-read-slot"):
            with self.subTest(cid): self.assertEqual(run(cid, doc=d), run(cid))


if __name__ == "__main__": unittest.main()
