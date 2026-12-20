"""P4-F D1a: the wire 2.29.0 interpretation-evidence manifest, its two clean scenarios and Tyr's preflight.

Rules: fixtures/solution-intake/interpretation-evidence-2.29.0/RULES.md. The expected results (oracle.json) were written
separately from the rules, the schemas and the bundles, without the code under test.
"""
import copy, hashlib, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_contracts_23 as c23, interpretation_contracts_211 as c211
import interpretation_virtual_runs_210 as v210, interpretation_virtual_runs_213 as v213
import interpretation_conversion_plans_216 as cp
import p3a_contracts as p3a

F = R/"fixtures/solution-intake/interpretation-evidence-2.29.0"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = json.loads((F/"oracle.json").read_text(encoding="utf-8"))
SCENARIOS = {"g23-temp": (c23.check_generation_contract_23, v210), "g211-recipe-a": (c211.check_generation_contract_211, v213)}


def text(v): return (json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
def sha(b): return hashlib.sha256(b).hexdigest()


def _walk(doc, pointer):
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.split("/")[1:]]
    node = doc
    for p in parts[:-1]: node = node[int(p)] if isinstance(node, list) else node[p]
    return node, (int(parts[-1]) if isinstance(node, list) else parts[-1])


def apply(root, change):
    """One change of cases.json, then every proposal entry's SHA-256 recomputed."""
    if change is None: return
    src = root/change["file"]
    if change["op"] == "replace": src.write_bytes((R/change["from"]).read_bytes()); doc = None
    else: doc = json.loads(src.read_text(encoding="utf-8"))
    if doc is None: pass
    elif change["op"] == "remove":
        node, key = _walk(doc, change["pointer"]); del node[key]
    else:
        node, key = _walk(doc, change["pointer"]); node[key] = copy.deepcopy(change["value"])
    dest = root/change["to"] if change["op"] == "copy" else src
    if doc is not None: dest.write_bytes(text(doc))
    proposal = json.loads((root/"proposal.json").read_text(encoding="utf-8"))
    if change["op"] == "replace":
        new = json.loads(src.read_text(encoding="utf-8"))
        for e in proposal["files"]:
            if e["path"] == change["file"]: e.update(kind=new["kind"], id=new["id"], version=new["version"])
    if change["op"] == "copy":
        proposal["files"].append({"path": change["to"], "kind": doc["kind"], "id": doc["id"], "version": doc["version"], "sha256": ""})
        proposal["files"].sort(key=lambda e: e["path"])
    for e in proposal["files"]: e["sha256"] = sha((root/e["path"]).read_bytes())
    (root/"proposal.json").write_bytes(text(proposal))


def run_case(case):
    """The package check's error codes for one case, in order, or "ok"."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)/"bundle"; shutil.copytree(F/case["base"], root); apply(root, case["change"])
        errors, _ = p3a.validate_package(root)
    return "ok" if not errors else [e["ruleCode"] for e in errors]


def load(path): return ii.parse((path).read_text(encoding="utf-8"))


class OracleCases(unittest.TestCase):
    def test_every_case_matches_the_oracle(self):
        expected = {c["case"]: c["result"] for c in ORACLE["cases"]}
        self.assertEqual(sorted(expected), sorted(c["case"] for c in CASES))
        for case in CASES:
            with self.subTest(case=case["case"]): self.assertEqual(run_case(case), expected[case["case"]])

    def test_manifest_facts_match_the_oracle(self):
        for name, facts in ORACLE["scenarios"].items():
            m = json.loads((F/"valid"/name/"interpretation/0.json").read_text(encoding="utf-8"))
            with self.subTest(scenario=name):
                self.assertEqual(m["unconfirmed"], facts["unconfirmed"])
                self.assertEqual(m["planBasis"]["workspace"], facts["planWorkspace"])
                self.assertEqual(len(m["planInputs"]), facts["planInputs"])
                self.assertEqual(len(m["editor"]["decisions"]), facts["decisions"])
                self.assertEqual(m["equivalence"]["caseIds"], facts["caseIds"])
                self.assertEqual(m["status"], facts["status"])
                self.assertEqual(m["targets"]["mappingId"], facts["mappingId"])


class Files(unittest.TestCase):
    def test_generator_is_current(self):
        r = subprocess.run([sys.executable, "-B", str(R/"scripts/generate_interpretation_evidence_229.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_earlier_wire_contracts_unchanged(self):
        # 2.29.0 adds a version: the D0 manifest and proposal schemas stay as they were, apart from the version strings.
        for kind in ("common", "mapping-proposal"):
            old = (R/f"contracts/2.28.0/{kind}.schema.json").read_text(encoding="utf-8")
            new = (R/f"contracts/2.29.0/{kind}.schema.json").read_text(encoding="utf-8")
            self.assertEqual(new, old.replace("2.28.0", "2.29.0"))


class Scenarios(unittest.TestCase):
    """Each bundle's carried documents are what the merged stage C code accepts: the contract's check passes, the run
    passes on the clean wire set, the plan is a candidate and still current, and its workspace rows are planInputs."""

    def test_carried_documents_pass_the_merged_checks(self):
        for name, (check, runs) in SCENARIOS.items():
            B = F/"valid"/name; m = json.loads((B/"interpretation/0.json").read_text(encoding="utf-8"))
            doc = lambda pin: load(B/"data/interp"/(pin["evidence"]["id"] + ".json"))
            s, b, p = (doc(m["mimir"][k]) for k in ("snapshot", "bundle", "profile"))
            e = m["editor"]; context = doc(e["semanticContext"]); decisions = [doc(x) for x in e["decisions"]]
            contract, run, plan = doc(e["generationContract"]), doc(e["virtualRun"]), doc(e["conversionPlan"])
            proposal = json.loads((B/"proposal.json").read_text(encoding="utf-8"))
            wire = {(x["kind"], x["id"], x["version"]): (B/x["path"]).read_bytes() for x in proposal["files"]
                    if x["kind"] in ("source-definition", "value-graph", "semantic-definition", "target-instance", "mapping-set")}
            with self.subTest(scenario=name):
                check(contract, s, b, p, decisions, context, wire)
                runs.check(run, contract, wire)
                self.assertEqual(run["body"]["status"], "passed-in-scope")
                given = {"inputs": {"snapshot": s, "bundle": b, "profile": p, "decisions": decisions, "context": context}, "wire": wire}
                self.assertEqual(cp.check(plan, contract, given, run)["status"], "candidate")
                rows = sorted([r["kind"], r["id"], r["version"], r["sha256"]] for r in m["planInputs"])
                self.assertEqual(hashlib.sha256(ii.jcs(rows).encode("utf-8")).hexdigest(), m["planBasis"]["workspace"])
                self.assertEqual(m["planBasis"], plan["body"]["basis"])
                self.assertEqual(m["targets"], plan["body"]["target"])

    def test_no_approval_and_no_runtime_claim(self):
        for name in SCENARIOS:
            m = json.loads((F/"valid"/name/"interpretation/0.json").read_text(encoding="utf-8"))
            with self.subTest(scenario=name):
                self.assertEqual((m["status"]["signedApproval"], m["status"]["runtimeConfirmation"]), ("not-requested", "unknown"))
                self.assertEqual(m["mimir"]["profileClass"], "synthetic")
                self.assertIn("runtime operation is not confirmed", m["unconfirmed"])


if __name__ == "__main__":
    unittest.main()
