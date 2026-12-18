"""P4-F stage C (C3b): editor 2.15.0 template changes and object applications (fixtures/solution-intake/template-change-2.15.0/RULES.md).

Results are compared with oracle.json, written from the rules and fixtures without reading the implementation. A template
change classifies what a new revision changes member by member and what that requires; a meaning changed under the same
URI is refused. An application pins one template revision and one equipment. Editor documents only: nothing adopts,
submits or writes a lifecycle event. Fixtures are synthetic and imply no product support."""
import builtins, copy, json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_template_changes_215 as tc, interpretation_templates_214 as t214, interpretation_intake as ii

F = R/"fixtures/solution-intake/template-change-2.15.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))
PARTS = {(d["kind"], d["id"], d["version"]): d for d in (ii.load(p) for sub in ("parts", "templates", "templates-invalid") for p in sorted((F/sub).glob("*.json")))}


def load(rel): return ii.load(F/rel)
def restamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def pin(d): return {k: d[k] for k in ("kind", "contractVersion", "id", "version", "digest")}
def judge(f, *args):
    try: return f(*args)
    except ii.Violation as e: return {"code": e.code}
def tpl(name): return load(f"templates/{name}.json")
def classes(a, b, rename=None): return {e["member"]: e["change"] for e in tc.classify(tpl(a), tpl(b), PARTS, rename or {})}


def compare(c):
    return judge(tc.compare_applications, load(c["old"]), load(c["new"]), PARTS, load(c["change"]) if c["change"] else None)


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current(self):
        import generate_template_changes_215 as g
        for rel, text in g.files().items():
            with self.subTest(rel): self.assertEqual((F/rel).read_text(encoding="utf-8"), text)

    def test_every_case_has_an_oracle_entry(self):
        for k in ("changes", "applications", "runs", "compares"):
            with self.subTest(k): self.assertEqual(sorted(x["id"] for x in CASES[k]), sorted(ORACLE[k]))

    def test_every_template_passes_the_2_14_0_check(self):
        for p in sorted((F/"templates").glob("*.json")):
            with self.subTest(p.name): self.assertTrue(t214.check(ii.load(p), PARTS)["ok"])


class Oracle(unittest.TestCase):
    def test_changes_match_the_oracle(self):
        for x in CASES["changes"]:
            with self.subTest(x["id"]): self.assertEqual(judge(tc.check_change, load(x["document"]), PARTS), ORACLE["changes"][x["id"]])

    def test_applications_match_the_oracle(self):
        for x in CASES["applications"]:
            with self.subTest(x["id"]): self.assertEqual(judge(tc.check_application, load(x["document"]), PARTS), ORACLE["applications"][x["id"]])

    def test_runs_match_the_oracle(self):
        for x in CASES["runs"]:
            with self.subTest(x["id"]): self.assertEqual(tc.evaluate_application(load(x["application"]), PARTS, x["case"]), ORACLE["runs"][x["id"]])

    def test_compares_match_the_oracle(self):
        for x in CASES["compares"]:
            with self.subTest(x["id"]): self.assertEqual(compare(x), ORACLE["compares"][x["id"]])


class Classification(unittest.TestCase):
    def test_section_6_changes(self):
        self.assertEqual(classes("v1.0.0", "v1.1.0-address", {"completedCount": "doneCount"})["goodCount"], "address")
        self.assertEqual(classes("v1.0.0", "v1.1.0-address")["goodCount"], "rule-change")
        self.assertEqual(classes("v1.0.0", "v1.2.0-equivalent-rule")["operationState"], "rule-change")
        self.assertEqual(classes("v1.0.0", "v1.3.0-eager")["operationState"], "rule-change")
        self.assertEqual(classes("v1.0.0", "v1.4.0-run-first")["operationState"], "meaning-change")
        self.assertEqual(classes("v1.0.0", "v1.5.0-run-first-new-uri")["operationState"], "new-meaning")
        self.assertEqual(classes("v1.0.0", "v1.6.0-scope-unknown")["goodCount"], "meaning-change")
        self.assertEqual(classes("v1.0.0", "v1.7.0-good-from-field")["goodCount"], "meaning-change")
        self.assertEqual(set(classes("v1.0.0", "v1.9.0-slow-record").values()), {"rule-change", "unchanged"})
        self.assertEqual(set(classes("v1.0.0", "v1.0.1-same").values()), {"unchanged"})

    def test_a_table_is_every_valid_combination(self):
        lazy, swapped, eq = (load(f"parts/{n}.json") for n in ("state-lazy", "state-run-first", "state-equivalent"))
        self.assertEqual(tc.table(lazy, {}), [0, 1, 2, 2])  # (alarm, running): ff, ft, tf, tt
        self.assertEqual(tc.table(swapped, {}), [0, 1, 2, 1])
        self.assertEqual(tc.table(eq, {}), tc.table(lazy, {}))
        self.assertEqual(tc.table(lazy, {"alarmActive": "zAlarm"}), [0, 2, 1, 2])  # input order follows the renamed names

    def test_rules_without_a_table_are_not_called_equivalent(self):
        r = load("parts/state-lazy.json"); r["body"]["inputs"][1]["type"] = "Int32"
        self.assertIsNone(tc.table(r, {}))
        wide = load("parts/state-lazy.json"); wide["body"]["inputs"] = [{"name": f"x{i}", "type": "Boolean"} for i in range(9)]
        self.assertIsNone(tc.table(wide, {}))

    def test_a_kept_uri_never_hides_a_meaning_change(self):
        for cid in ("refused-priority-same-uri", "refused-scope-same-uri", "refused-derivation-same-uri", "refused-declared-changed-address"):
            x = next(c for c in CASES["changes"] if c["id"] == cid)
            with self.subTest(cid): self.assertEqual(judge(tc.check_change, load(x["document"]), PARTS), {"code": "change.uri-overwrite"})

    def test_requirements_follow_the_class(self):
        self.assertEqual(tc.REQUIRES, {"new-meaning": ["impact-review", "new-uri"], "meaning-change": ["impact-review", "new-uri"],
                                       "rule-change": ["new-template-pin", "virtual-test"], "address": ["new-application-pin", "virtual-test"], "unchanged": []})
        out = tc.check_change(load("valid/derivation-new-uri.json"), PARTS)
        self.assertEqual(out["requires"], ["impact-review", "new-template-pin", "new-uri", "virtual-test"])

    def test_free_text_is_not_a_change(self):
        b = tpl("v1.0.1-same"); b["body"]["members"][0]["meaning"] = "reworded"; b["body"]["facts"][0]["statement"] = "reworded"; restamp(b)
        self.assertEqual(set(e["change"] for e in tc.classify(tpl("v1.0.0"), b, dict(PARTS) | {(b["kind"], b["id"], b["version"]): b}, {})), {"unchanged"})


class Applications(unittest.TestCase):
    def test_a_new_revision_never_reaches_an_application(self):
        # The parts hold every revision; the application is evaluated with the one it pins.
        x = next(r for r in CASES["runs"] if r["id"] == "eq01-alarm-and-run")
        self.assertEqual(tc.evaluate_application(load(x["application"]), PARTS, x["case"])["object"]["operationState"], 2)
        y = next(r for r in CASES["runs"] if r["id"] == "eq01-run-first-alarm-and-run")
        self.assertEqual(tc.evaluate_application(load(y["application"]), PARTS, y["case"])["object"]["operationState"], 1)
        only_new = {k: v for k, v in PARTS.items() if not (k[1] == "syn-t215.mes" and k[2] == "1.0.0")}
        self.assertEqual(judge(tc.check_application, load("applications/eq01-1.0.0.json"), only_new), {"code": "application.template-stale"})

    def test_an_application_never_moves(self):
        c = next(x for x in CASES["compares"] if x["id"] == "moved")
        self.assertEqual(compare(c), {"code": "application.identity-moved"})
        self.assertTrue(tc.check_application(load("applications/eq02-1.0.0.json"), PARTS)["ok"])

    def test_a_template_revision_needs_its_change(self):
        self.assertEqual(compare(next(x for x in CASES["compares"] if x["id"] == "address-template-without-change")), {"code": "application.change-missing"})
        bad = load("refused/classification-tampered.json")
        self.assertEqual(judge(tc.compare_applications, load("applications/eq01-1.0.0.json"), load("applications/eq01-1.1.0-address.json"), PARTS, bad),
                         {"code": "change.classification-mismatch"})

    def test_calibration_bindings_are_range_checked(self):
        # No fixture template uses a calibration constant; this builds one on the C1b calibrated context.
        cal = ii.load(R/"fixtures/solution-intake/record-context-2.9.0/valid/calibrated.json")
        t = tpl("v1.0.0"); b = t["body"]; b["record"]["context"] = pin(cal)
        b["members"] = [b["members"][0]]; b["derive"] = [{"member": "equipmentId", "from": "constant", "constant": "lineIdentity"}]
        b["slots"] = []; b["conditions"] = []; restamp(t)
        parts = dict(PARTS) | {(cal["kind"], cal["id"], cal["version"]): cal, (t["kind"], t["id"], t["version"]): t}
        app = load("applications/eq01-1.0.0.json"); a = app["body"]; a["template"] = pin(t); a["key"] = {"lineId": "L1"}; a["addresses"] = {}
        for v, ok in (("0.5", True), ("2.0", True), ("2.05", False), ("0.49", False), ("1", True)):
            a["bindings"] = {"lineIdentity": "L1", "scaleFactor": v}
            with self.subTest(v): self.assertEqual(judge(tc.check_application, restamp(app), parts).get("ok", False), ok)


class Boundaries(unittest.TestCase):
    def test_no_wire_or_intake_entry_takes_these_documents(self):
        for rel in ("valid/address.json", "applications/eq01-1.0.0.json"):
            with self.subTest(rel), self.assertRaises(ii.Violation) as e: ii.check(load(rel))
            self.assertEqual(e.exception.code, "contract.kind-unknown")
        for p in (R/"backend").glob("*.py"):
            if p.name not in ("interpretation_template_changes_215.py", "interpretation_intake.py"):
                text = p.read_text(encoding="utf-8")
                with self.subTest(p.name): self.assertNotIn("template-change", text); self.assertNotIn("object-application", text)

    def test_checks_change_nothing_and_read_no_file(self):
        docs = [load("valid/derivation-new-uri.json"), load("applications/eq01-1.0.0.json"), load("applications/eq01-1.1.0-address.json"), load("valid/address.json")]
        before = (copy.deepcopy(docs), copy.deepcopy(PARTS))
        with patch.object(builtins, "open", side_effect=AssertionError("file read")), patch.object(Path, "read_text", side_effect=AssertionError("file read")):
            tc.check_change(docs[0], PARTS); tc.check_application(docs[1], PARTS); tc.compare_applications(docs[1], docs[2], PARTS, docs[3])
        self.assertEqual((docs, PARTS), before)


if __name__ == "__main__": unittest.main()
