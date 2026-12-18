"""P4-F stage A: the synthetic-pio-like and synthetic-kepware-like scenario sets (fixtures/solution-intake/synthetic-1.1.0/RULES.md).

Closures, conversion blockers and candidate eligibility are checked against oracle.json, written independently of the code;
si-trace.json says which stage A part of each SI these cases cover. The sets are virtual profiles written by Tyr, not any
product's export format, and passing them says nothing about product support."""
import builtins, copy, io, json, random, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_closure as cl, interpretation_intake as ii

F = R/"fixtures/solution-intake/synthetic-1.1.0"
EDITOR = R/"fixtures/solution-intake/editor-2.0.0/valid"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))
DOCS = ("interpretation-snapshot.json", "source-bundle.json", "interpretation-profile.json")


def load(set_name, f): return ii.load(F/CASES["sets"][set_name]/f)
def depth(set_name): return load(set_name, "interpretation-profile.json")["body"]["limits"]["maxReferenceDepth"]


def judge(snapshot, endpoint, d):
    c = cl.closure(snapshot, endpoint, d)
    blockers = [{"kind": k, "ref": r} for k, r in cl.conversion_blockers(c)]
    return {"closure": c, "blockers": blockers, "candidateEligible": c["completeness"] == "complete" and not blockers}


class Fixtures(unittest.TestCase):
    def test_generated_files_are_current_and_received(self):
        import generate_synthetic_profiles as g
        for name, st in g.sets().items():
            for f, doc in st.documents().items():
                with self.subTest(f"{name}/{f}"): self.assertEqual((F/name/f).read_bytes(), g.render(doc))
        for name in CASES["sets"]:
            with self.subTest(name): ii.check_pinned(*(load(name, f) for f in DOCS))

    def test_tyr_sets_say_what_they_are(self):
        for name in ("synthetic-pio-like", "synthetic-kepware-like"):
            b = load(name, "source-bundle.json")["body"]; p = load(name, "interpretation-profile.json")["body"]
            self.assertEqual(b["origin"], "synthetic")
            self.assertIn("not the export format of any product", " ".join(p["knownGaps"]))
            self.assertFalse((F/name/"artifacts").exists())


class Oracle(unittest.TestCase):
    def test_matches_the_oracle(self):
        oracle = json.loads((F/"oracle.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual([(c["set"], c["endpoint"]) for c in CASES["cases"]], [(c["set"], c["endpoint"]) for c in oracle])
        for c in oracle:
            with self.subTest(f"{c['set']}:{c['endpoint']}"):
                self.assertEqual(judge(load(c["set"], "interpretation-snapshot.json"), c["endpoint"], depth(c["set"])), c["expected"])


class Determinism(unittest.TestCase):
    def test_order_of_snapshot_lists_does_not_matter(self):
        rng = random.Random(13)
        for name in CASES["sets"]:
            s, d = load(name, "interpretation-snapshot.json"), depth(name)
            for endpoint in [c["endpoint"] for c in CASES["cases"] if c["set"] == name]:
                want = judge(s, endpoint, d)
                for _ in range(4):
                    t = copy.deepcopy(s)
                    for k in ("nativeNodes", "referenceEdges", "claims", "unresolved"): rng.shuffle(t["body"][k])
                    with self.subTest(f"{name}:{endpoint}"): self.assertEqual(judge(t, endpoint, d), want)


class Trace(unittest.TestCase):
    def test_every_case_is_traced_and_every_trace_entry_exists(self):
        rows = json.loads((F/"si-trace.json").read_text(encoding="utf-8"))["rows"]
        traced = {(c["set"], c["endpoint"]) for r in rows for c in r["cases"]}
        self.assertEqual(traced, {(c["set"], c["endpoint"]) for c in CASES["cases"]})
        self.assertEqual(len({r["si"] for r in rows}), len(rows))
        for r in rows:
            for t in r["tests"]:
                module, cls, method = t.split(".")
                with self.subTest(f"{r['si']}: {t}"):
                    mod = sys.modules[__name__] if module == __name__ or module == Path(__file__).stem else __import__(module)
                    self.assertTrue(callable(getattr(getattr(mod, cls), method, None)), t)


class Tampering(unittest.TestCase):
    """SI12 on Tyr's side: a changed fact is refused, whether or not the digest was re-sealed."""
    def documents(self, set_name, endpoint, snapshot=None, status="candidate"):
        s = snapshot or load(set_name, "interpretation-snapshot.json"); p = load(set_name, "interpretation-profile.json")
        r = cl.closure(load(set_name, "interpretation-snapshot.json"), endpoint, depth(set_name))
        a = ii.load(EDITOR/"assessment-line1-temp.json"); b = a["body"]
        a["id"] = f"synthetic/{set_name}/assessment-{endpoint}"
        b["snapshotRef"], b["endpoint"], b["decisionRefs"] = ii._pin(s), {"nodeId": endpoint}, []
        b["closure"].update(nodeIds=r["nodeIds"], edgeIds=r["edgeIds"], completeness=r["completeness"])
        b["axes"]["capture"]["status"] = "unknown"
        a["digest"] = ii.digest(a)
        plan = ii.load(EDITOR/"plan-line1-temp.json"); b = plan["body"]
        plan["id"] = f"synthetic/{set_name}/plan-{endpoint}"
        b.update(assessmentRef=ii._pin(a), snapshotRef=ii._pin(s), profileRef=s["body"]["profileRef"], decisionRefs=[], status=status)
        b["mappings"][0]["nativeNodeId"] = endpoint
        plan["digest"] = ii.digest(plan)
        return plan, a, s, p

    def refused(self, code, run):
        with self.assertRaises(ii.Violation) as e: run()
        self.assertEqual(e.exception.code, code, str(e.exception))

    def test_retargeted_edge_changes_the_closure(self):
        s = load("synthetic-pio-like", "interpretation-snapshot.json")
        e = next(x for x in s["body"]["referenceEdges"] if x["edgeId"] == "e.p-l1-temp-raw"); e["targetNodeId"] = "n.p-l2-raw"
        s["digest"] = ii.digest(s)
        _, a, _, p = self.documents("synthetic-pio-like", "n.p-l1-temp", snapshot=s)
        self.refused("editor.closure-mismatch", lambda: ii.check_assessment(a, s, p))

    def test_changed_locator_breaks_the_digest(self):
        s = load("synthetic-kepware-like", "interpretation-snapshot.json"); s["body"]["nativeNodes"][0]["locator"]["at"]["line"] += 1
        self.refused("digest.mismatch", lambda: ii.check_pinned(s, load("synthetic-kepware-like", "source-bundle.json"),
                                                              load("synthetic-kepware-like", "interpretation-profile.json")))

    def test_assessment_pinned_to_another_snapshot(self):
        _, a, _, p = self.documents("synthetic-pio-like", "n.p-l1-temp")
        self.refused("pin.snapshot-mismatch", lambda: ii.check_assessment(a, load("synthetic-kepware-like", "interpretation-snapshot.json"),
                                                                         load("synthetic-kepware-like", "interpretation-profile.json")))

    def test_candidate_plan_over_a_blocker(self):
        for endpoint, ref in (("n.p-count", "stateful:n.p-count-script"), ("n.p-reset", "write:e.p-reset-script-write")):
            with self.subTest(endpoint):
                with self.assertRaises(ii.Violation) as e: ii.check_plan(*self.documents("synthetic-pio-like", endpoint))
                self.assertEqual(e.exception.code, "editor.plan-blocked"); self.assertIn(ref, str(e.exception))
        ii.check_plan(*self.documents("synthetic-pio-like", "n.p-count", status="blocked"))


class NoFiles(unittest.TestCase):
    """SI17 on Tyr's side: receiving and judging opens no file once the schemas are loaded."""
    def test_judging_opens_no_file(self):
        docs = {name: [load(name, f) for f in DOCS] for name in CASES["sets"]}
        depths = {name: depth(name) for name in CASES["sets"]}
        for kind in ("interpretation-snapshot", "source-bundle", "interpretation-profile"): ii._validator(kind, "1.1.0")
        def refuse(*a, **k): raise AssertionError("a file was opened")
        with patch.object(builtins, "open", refuse), patch.object(io, "open", refuse), \
                patch.object(Path, "read_bytes", refuse), patch.object(Path, "read_text", refuse), patch.object(Path, "open", refuse):
            for c in CASES["cases"]:
                ii.check_pinned(*docs[c["set"]]); judge(docs[c["set"]][0], c["endpoint"], depths[c["set"]])


if __name__ == "__main__":
    unittest.main()
