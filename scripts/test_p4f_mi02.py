"""P4-F D0 PR 1: E02 input suitability of the MI-02 Ignition snapshot, the editor 2.2.0 documents for Line1/Counter (n.4),
the independent oracle run through Tyr's real mapping preview, and the wire 2.28.0 interpretation-evidence contract.

A plan reaches at most "candidate"; adoption and the 2.28.0 submission are tested in test_p4f_d0_adoption. Negative cases are built with
p4f_d0_fixtures.build(edits), so every digest and pin around the edit is re-sealed and only the edited fact is wrong.
"""
import copy, hashlib, json, shutil, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_closure as ic
import p4f_d0_fixtures as fx
import preview
import sample_quality as sq
import server
import validate_contracts as vc

D0 = R/"fixtures/p4f-d0"
MI02 = R/"fixtures/mi02/valid"
# Endpoints of the MI-02 snapshot whose closure is complete with no conversion blocker (write, stateful, state unknown).
SUITABLE = {"n.4": "Line1/Counter", "n.6": "Line1/Motor1", "n.7": "Line1/Motor1/Running", "n.11": "Line1/Motor2",
            "n.12": "Line1/Motor2/Running", "n.23": "Line1/Mode", "n.25": "_types_/SmartMotor", "n.26": "_types_/SmartMotor/Running",
            "n.30": "_types_/Motor", "n.31": "_types_/Motor/Running"}


def snapshot(): return ii.load(MI02/"interpretation-snapshot.json")


def check(files):
    """The full 2.2.0 plan check over one built set, the wire files and oracle result passed as raw bytes."""
    d = files[None]; m = d["mimir"]
    wire = {(doc["kind"], doc["id"], doc["version"]): files[fx.WIRE_FILES[k]] for k, doc in d["wire"].items()}
    return ii.check_plan(d["plan"], d["assessment"], m["interpretation-snapshot"], m["interpretation-profile"], d["decisions"],
                         bundle=m["source-bundle"], semantic_context=d["semantic-context"], generation_contract=d["generation-contract"],
                         wire=wire, oracle_result=files["oracle/result.json"])


class InputSuitability(unittest.TestCase):
    """MVP-PLAN P4-F A: E02 input suitability. The MI-02 snapshot is the Ignition 8.3.10 export, not a synthetic set."""

    def test_every_endpoint_closure(self):
        s = snapshot(); ii.check_pinned(s, ii.load(MI02/"source-bundle.json"), ii.load(MI02/"interpretation-profile.json"))
        depth = ii.load(MI02/"interpretation-profile.json")["body"]["limits"]["maxReferenceDepth"]; suitable = {}
        for n in s["body"]["nativeNodes"]:
            c = ic.closure(s, n["nodeId"], depth)
            self.assertEqual(c["captureScope"], "unknown", n["nodeId"])
            if c["completeness"] == "complete" and not ic.conversion_blockers(c): suitable[n["nodeId"]] = n["nativeId"]
        self.assertEqual(suitable, SUITABLE)
        self.assertEqual(len(s["body"]["nativeNodes"]), 34)

    def test_counter_closure_and_what_lies_outside(self):
        s = snapshot(); b = s["body"]; c = ic.closure(s, "n.4", 64)
        self.assertEqual((c["nodeIds"], c["edgeIds"], c["completeness"], c["reasons"]), (["n.4"], [], "complete", []))
        self.assertEqual((c["captureScope"], c["eventEdgeIds"], c["writeTargets"], c["stateUnknownNodeIds"], c["statefulNodeIds"]), ("unknown", [], [], [], []))
        # Exactly the unresolved items outside the closure, by the nodeId / edgeId / affectedNodeIds touch rule.
        touching = [u["issueId"] for u in b["unresolved"] if u.get("nodeId") == "n.4" or u.get("edgeId") in c["edgeIds"] or "n.4" in u["affectedNodeIds"]]
        self.assertEqual(touching, [])
        out = ii.exclusions(s, c, "n.4")
        self.assertEqual([x["unresolvedId"] for x in out], [u["issueId"] for u in b["unresolved"]])
        self.assertEqual((len(out), c["outsideUnresolved"]), (22, 22))
        self.assertEqual([x["unresolvedId"] for x in out if x["relation"] == "contained-by-endpoint"], ["u.1"])
        # n.4: memory tag, no readOnly claim, no state field.
        n4 = next(n for n in b["nativeNodes"] if n["nodeId"] == "n.4")
        self.assertNotIn("state", n4)
        claims = {(c_["subject"]["field"], c_["value"]) for c_ in b["claims"] if c_["subject"]["nodeId"] == "n.4"}
        self.assertEqual(claims, {("dataType", "Int4"), ("valueSource", "memory"), ("historyEnabled", True)})
        self.assertFalse([c_ for c_ in b["claims"] if c_["subject"]["nodeId"] == "n.4" and c_["subject"]["field"] == "readOnly"])
        # n.5, the event script, is contained by n.4, writes Line1/Mode and is not in the closure.
        edges = {e["edgeId"]: e for e in b["referenceEdges"]}
        self.assertEqual((edges["e.7"]["owner"]["nodeId"], edges["e.7"]["relation"], edges["e.7"]["targetNodeId"]), ("n.4", "contains", "n.5"))
        writes = [e for e in b["referenceEdges"] if e["owner"]["nodeId"] == "n.5" and e.get("access") == "write"]
        mode = next(n for n in b["nativeNodes"] if n["nativeId"] == "Line1/Mode")
        self.assertEqual([e["targetNodeId"] for e in writes], [mode["nodeId"]])
        self.assertNotIn("n.5", c["nodeIds"])
        self.assertEqual(next(n for n in b["nativeNodes"] if n["nodeId"] == "n.5")["state"], "unknown")


class Fixtures(unittest.TestCase):
    def test_committed_files_are_the_generated_ones(self):
        files = fx.build(); files.pop(None)
        for rel, b in files.items():
            with self.subTest(rel): self.assertEqual((D0/rel).read_bytes(), b)
        self.assertNotIn("oracle/cases.json", files)
        present = {p.relative_to(D0).as_posix() for p in D0.rglob("*") if p.is_file()}
        self.assertEqual(present, set(files) | {"oracle/cases.json", "oracle/ORACLE-NOTES.md"})

    def test_every_document_passes_intake(self):
        files = fx.build(); d = files[None]; m = d["mimir"]
        for rel in files:
            if rel and rel.startswith("editor/"):
                with self.subTest(rel): ii.check(ii.load(D0/rel))
        ii.check_decisions(d["decisions"], m["interpretation-snapshot"])
        ii.check_assessment(d["assessment"], m["interpretation-snapshot"], m["interpretation-profile"], d["decisions"])
        check(files)
        self.assertEqual(d["plan"]["body"]["status"], "candidate")
        self.assertEqual({x["body"]["reviewer"] for x in d["decisions"]}, {"synthetic-reviewer:d0-fixture"})

    def test_wire_files_are_what_tyr_builds_and_saves(self):
        w = vc.load(D0/"workspace.json"); plan = ii.load(D0/"editor/plan.json")["body"]
        with tempfile.TemporaryDirectory() as t:
            server.build_package(w, Path(t)); proposal = vc.load(Path(t)/"proposal.json")
            self.assertEqual(server.v2.p3.validate_package(Path(t))[0], [])
            built = {(e["kind"], e["id"], e["version"]): e["sha256"] for e in proposal["files"]}
            for m in plan["mappings"]:
                self.assertEqual(built[(m["target"]["kind"], m["target"]["id"], m["target"]["version"])], m["target"]["sha256"])
            store = server.Store(Path(t)/"db.sqlite3"); store.migrate(0, {}); saved = store.save(1, w)
        self.assertEqual((saved["revision"], saved["findings"]), (plan["workspace"]["revision"], []))
        self.assertEqual(sq.digest(w), plan["workspace"]["sha256"])

    def test_declared_and_unknown_stay_apart(self):
        d = fx.build()[None]; sc = d["semantic-context"]["body"]; g = d["generation-contract"]["body"]
        self.assertEqual((sc["valueCategory"]["value"], sc["valueCategory"]["confirmation"]["status"]), ("unknown", "unknown"))
        self.assertEqual(sc["scope"]["text"], "the integer value of Ignition tag Line1/Counter as read")
        self.assertEqual({x["field"]: x["value"] for x in g["declarations"]}, {"unit": "1", "accessMode": "read"})
        self.assertEqual((g["captureScope"], g["transform"]["ruleId"], g["closure"]["nodeIds"], g["closure"]["edgeIds"]), ("unknown", "int4-to-int32", ["n.4"], []))
        self.assertEqual(d["assessment"]["body"]["axes"]["capture"]["status"], "unknown")


class Oracle(unittest.TestCase):
    """The oracle's expected values are hand-written; the preview is the real one (backend/preview.run), not a mock."""

    def test_expected_values_follow_the_int32_rule(self):
        cases = vc.load(D0/"oracle/cases.json"); lo, hi = -2**31, 2**31 - 1
        self.assertEqual([c["caseId"] for c in cases["cases"]], ["zero", "one", "int32-max", "int32-min", "missing", "bad-quality", "above-int32", "below-int32"])
        for c in cases["cases"]:
            with self.subTest(c["caseId"]):
                sample = c["sample"]; good = sample is not None and sample["quality"] == "good" and lo <= int(sample["value"]["typedValue"]) <= hi
                if good: self.assertEqual(c["expected"], {"quality": "good", "value": int(sample["value"]["typedValue"]), "valueType": "Int32", "unit": {"status": "known", "code": "1"}})
                else: self.assertEqual(c["expected"], {"quality": "bad", "value": None})

    def test_preview_matches_the_oracle(self):
        cases = vc.load(D0/"oracle/cases.json"); w = vc.load(D0/"workspace.json"); ran = 0
        for c in cases["cases"]:
            with self.subTest(c["caseId"]):
                samples = {} if c["sample"] is None else {cases["sourceId"]: copy.deepcopy(c["sample"])}
                report = preview.run(copy.deepcopy(w), "d0-line1-counter-mapping", "counter", samples, fx.WORKSPACE_REVISION, copy.deepcopy(cases["evaluationContext"]))
                self.assertEqual(fx.observe(report), c["expected"])
                self.assertFalse(report["persisted"]); self.assertEqual(report["deviceCommunication"], "excluded")
                if c["expected"]["quality"] == "good": self.assertIn("typed-input", [t["stage"] for t in report["trace"]])
                ran += 1
        self.assertEqual(ran, 8)
        result = vc.load(D0/"oracle/result.json")
        self.assertEqual(result["casesSha256"], hashlib.sha256((D0/"oracle/cases.json").read_bytes()).hexdigest())
        self.assertTrue(all(c["expected"] == c["observed"] for c in result["cases"]))


class Refusals(unittest.TestCase):
    def refused(self, code, edits=None, files=None, **swap):
        files = files or fx.build(edits)
        if swap: files[None]["mimir"] = {**files[None]["mimir"], **swap}
        with self.assertRaises(ii.Violation) as e: check(files)
        self.assertEqual(e.exception.code, code, str(e.exception))

    def test_empty_decision_refs(self):
        self.refused("editor.plan-decisions-empty", {"plan": lambda d: d["body"].update(decisionRefs=[])})

    def test_decision_for_another_endpoint(self):
        mode = {"type": "node", "id": "n.23"}
        self.refused("editor.decision-endpoint-mismatch", {"decision-1": lambda d: d["body"].update(target=mode)})
        self.refused("editor.decision-endpoint-mismatch", {"decision-2": lambda d: d["body"].update(target=mode)})
        self.refused("editor.decision-endpoint-mismatch", {"decision-5": lambda d: d["body"].update(target=mode)})

    def test_plan_endpoint_differs_from_assessment(self):
        def other(d):
            for m in d["body"]["mappings"]: m["nativeNodeId"] = "n.23"
        self.refused("editor.endpoint-mismatch", {"plan": other})

    def test_validation_failed(self):
        self.refused("editor.plan-validation-not-passed", {"plan": lambda d: d["body"]["validation"].update(status="failed")})

    def test_losses_added(self):
        loss = {"nodeId": "n.4", "kind": "unsupported-behavior", "description": "the valueChanged script is not carried"}
        self.refused("editor.plan-overclaimed", {"plan": lambda d: d["body"].update(losses=[loss])})

    def test_oracle_mismatch(self):
        self.refused("editor.equivalence-not-passed", {"oracle-result": lambda r: r["cases"][2]["observed"].update(value=2147483646)})
        files = fx.build(); files["oracle/result.json"] = files["oracle/result.json"].replace(b'"value": 1,', b'"value": 2,', 1)
        self.refused("pin.oracle-mismatch", files=files)

    def test_snapshot_contract_1_0_0(self):
        s = snapshot(); s["contractVersion"] = "1.0.0"; s["digest"] = ii.digest(s)
        self.refused("editor.snapshot-version-unsupported", **{"interpretation-snapshot": s})

    def test_unknown_field(self):
        self.refused("contract.schema", {"plan": lambda d: d["body"].update(adopted=True)})
        self.refused("contract.schema", {"generation-contract": lambda d: d["body"].update(note="x")})

    def test_no_status_beyond_candidate(self):
        for status in ("adopted", "submitted", "approved"):
            with self.subTest(status): self.refused("contract.schema", {"plan": lambda d: d["body"].update(status=status)})
        s = vc.load(R/"editor-contracts/2.2.0/conversion-plan.schema.json")["properties"]["body"]["properties"]["status"]["enum"]
        self.assertEqual(s, ["draft", "blocked", "candidate"])

    def test_binding_and_scope_changes(self):
        self.refused("wire.tag-path-mismatch", {"workspace": lambda w: w["sources"][0]["definition"]["access"].update(tagPath="Line1/Mode")})
        self.refused("wire.solution-unsupported", {"workspace": lambda w: w["sources"][0]["definition"]["access"].update(solutionVersion="8.1.0")})
        self.refused("editor.declaration-mismatch", {"workspace": lambda w: w["sources"][0]["definition"].update(accessMode="read-write")})
        self.refused("editor.exclusions-mismatch", {"generation-contract": lambda d: d["body"]["exclusions"].pop()})
        self.refused("editor.exclusions-mismatch", {"generation-contract": lambda d: d["body"]["exclusions"][1].update(relation="outside-closure")})
        self.refused("editor.closure-digest-mismatch", {"generation-contract": lambda d: d["body"]["closure"].update(digest="0" * 64)})
        self.refused("editor.capture-mismatch", {"generation-contract": lambda d: d["body"].update(captureScope="declared-complete")})
        files = fx.build(); files["wire/source-definition.json"] = files["wire/source-definition.json"].replace(b"Line1/Counter", b"Line1/Mode")
        self.refused("pin.wire-mismatch", files=files)

    def test_native_key_shared_by_another_node(self):
        def twin(s):
            n4 = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == "n.4")
            s["body"]["nativeNodes"].append({**{k: n4[k] for k in ("namespace", "nativeId", "kind", "locator")}, "nodeId": "n.twin"})
        self.refused("editor.native-key-ambiguous", {"interpretation-snapshot": twin})

    def test_tampered_mimir_document(self):
        s = snapshot(); s["body"]["coverage"]["capture"] = "declared-complete"
        self.refused("digest.mismatch", **{"interpretation-snapshot": s})


class Contracts(unittest.TestCase):
    def test_editor_2_2_common_keeps_every_earlier_definition(self):
        new = vc.load(R/"editor-contracts/2.2.0/common.schema.json")
        self.assertEqual(new["$id"], "urn:tyr:editor:2.2.0:common.schema.json")
        for v in ("2.0.0", "2.1.0"):
            for k, d in vc.load(R/f"editor-contracts/{v}/common.schema.json")["$defs"].items():
                with self.subTest(f"{v}:{k}"): self.assertEqual(new["$defs"][k], d)
        self.assertEqual(set(new["$defs"]) - set(vc.load(R/"editor-contracts/2.1.0/common.schema.json")["$defs"]),
                         {"semanticContextRef", "generationContractRef", "memberPath", "wireDocumentPin", "closurePin", "endpointPin",
                          "exclusion", "confirmation", "transformRuleId", "oraclePin"})
        self.assertEqual(new["$defs"]["transformRuleId"]["enum"], ["int4-to-int32"])

    def test_editor_registration(self):
        self.assertEqual(ii.EDITOR_VERSIONS, ("2.0.0", "2.1.0", "2.2.0", "2.3.0", "2.4.0", "2.5.0", "2.6.0", "2.7.0", "2.8.0", "2.9.0", "2.10.0", "2.11.0", "2.12.0", "2.13.0", "2.14.0", "2.15.0", "2.16.0"))  # 2.3.0 to 2.16.0 are loaded for their own checks; VERSIONS below keeps check() off it
        self.assertNotIn("condition-rule", ii.VERSIONS)  # 2.8.0 condition rules are checked only by interpretation_conditions_28
        self.assertNotIn("record-context", ii.VERSIONS)  # 2.9.0 record contexts are checked only by interpretation_records_29
        self.assertNotIn("virtual-run", ii.VERSIONS)  # 2.10.0 virtual runs are checked only by interpretation_virtual_runs_210
        self.assertEqual({k: ii.VERSIONS[k] for k in ("review-decision", "endpoint-assessment", "conversion-plan", "semantic-context", "generation-contract")},
                         {"review-decision": ("2.0.0",), "endpoint-assessment": ("2.0.0",), "conversion-plan": ("2.0.0", "2.2.0"),
                          "semantic-context": ("2.2.0",), "generation-contract": ("2.2.0",)})
        d = fx.build()[None]["semantic-context"]; d = dict(d, contractVersion="2.1.0")
        with self.assertRaises(ii.Violation) as e: ii.check(d)
        self.assertEqual(e.exception.code, "contract.version-unsupported")

    def test_wire_2_28_extends_2_27_only_where_intended(self):
        old, new = ((R/"contracts"/v/"mapping-proposal.schema.json").read_text(encoding="utf-8") for v in ("2.27.0", "2.28.0"))
        self.assertEqual(old.replace("2.27.0", "2.28.0"), new)
        old, new = (vc.load(R/"contracts"/v/"common.schema.json")["$defs"] for v in ("2.27.0", "2.28.0"))
        self.assertEqual(new["fileEntry"]["properties"]["kind"]["enum"], old["fileEntry"]["properties"]["kind"]["enum"] + ["interpretation-evidence"])
        self.assertEqual({k for k in old if old[k] != new[k]}, {"fileEntry"})
        s = vc.load(R/"contracts/2.28.0/interpretation-evidence.schema.json")
        self.assertEqual((s["properties"]["kind"]["const"], s["properties"]["schemaVersion"]["const"], s["additionalProperties"]), ("interpretation-evidence", "2.28.0", False))
        self.assertEqual(sorted(p.name for p in (R/"contracts/2.28.0").iterdir()), ["common.schema.json", "interpretation-evidence.schema.json", "mapping-proposal.schema.json"])

    def test_example_manifest_pins_the_fixture_documents(self):
        m = vc.load(D0/"wire-2.28.0/interpretation-evidence.json")
        self.assertEqual(list(vc.schema_validator("interpretation-evidence", "2.28.0").iter_errors(m)), [])
        self.assertEqual(server.v2.p3.schema_errors("interpretation-evidence", m), [])
        for role, f in (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile")):
            doc = ii.load(MI02/f"{f}.json"); pin = m["mimir"][role]
            self.assertEqual((pin["document"]["digest"], pin["sha256"]), (ii.digest(doc), hashlib.sha256((MI02/f"{f}.json").read_bytes()).hexdigest()))
        self.assertEqual(m["inputManifest"]["entries"], snapshot()["body"]["inputManifest"])
        plan = ii.load(D0/"editor/plan.json"); g = ii.load(D0/"editor/generation-contract.json")["body"]
        self.assertEqual(m["editor"]["conversionPlan"]["document"]["digest"], plan["digest"])
        self.assertEqual((m["closure"], m["exclusions"], m["endpoint"]), (g["closure"], g["exclusions"], g["endpoint"]))
        self.assertEqual(m["planWorkspace"], plan["body"]["workspace"])
        bad = copy.deepcopy(m); bad["extra"] = 1
        self.assertTrue(list(vc.schema_validator("interpretation-evidence", "2.28.0").iter_errors(bad)))
        bad = copy.deepcopy(m); bad["mimir"]["contractVersion"] = "1.0.0"
        self.assertTrue(list(vc.schema_validator("interpretation-evidence", "2.28.0").iter_errors(bad)))
        bad = copy.deepcopy(m); bad["transformRule"] = "int16-to-int32"
        self.assertTrue(list(vc.schema_validator("interpretation-evidence", "2.28.0").iter_errors(bad)))


class Envelope(unittest.TestCase):
    """Tyr's preflight (p3a_contracts) for 2.28.0. The package is assembled here by hand; the builder's own output is tested in test_p4f_d0_adoption."""
    PLACEHOLDER = b'{"about": "stand-in for Mimir fixtures/p2/mi02/input-manifest.json, which is not copied into Tyr"}\n'

    def package(self, root, version="2.28.0", manifest=True, drop=None):
        server.build_package(vc.load(D0/"workspace.json"), root)
        proposal = vc.load(root/"proposal.json"); m = vc.load(D0/"wire-2.28.0/interpretation-evidence.json")
        if manifest:
            m["inputManifest"]["sha256"] = hashlib.sha256(self.PLACEHOLDER).hexdigest()
            carried = {"interp-input-manifest": self.PLACEHOLDER}
            for role, f in (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile")):
                carried[m["mimir"][role]["evidence"]["id"]] = (MI02/f"{f}.json").read_bytes()
            for name, rel in [("assessment", "editor/assessment.json"), *((f"decision-{i}", f"editor/decision-{i}.json") for i in range(1, 6)),
                              ("semantic-context", "editor/semantic-context.json"), ("generation-contract", "editor/generation-contract.json"),
                              ("conversion-plan", "editor/plan.json"), ("oracle-result", "oracle/result.json")]:
                carried["interp-" + name] = (D0/rel).read_bytes()
            (root/"data").mkdir(exist_ok=True)
            for i, (aid, content) in enumerate(carried.items()):
                if aid == drop: continue
                (root/f"data/interp-{i}.json").write_bytes(content)
                art = {"kind": "evidence-artifact", "schemaVersion": "1.1.0", "id": aid, "version": "1.0.0", "origin": "synthetic",
                       "file": {"path": f"data/interp-{i}.json", "sha256": hashlib.sha256(content).hexdigest(), "mediaType": "application/json"},
                       "capturedAt": "2026-12-18T00:00:00Z", "product": None, "scope": ["d0-line1"]}
                vc.save(root/f"evidence/interp-{i}.json", art)
                proposal["files"].append({"path": f"evidence/interp-{i}.json", "kind": "evidence-artifact", "id": aid, "version": "1.0.0", "sha256": vc.hashed(root/f"evidence/interp-{i}.json")})
            vc.save(root/"interpretation-evidence.json", m)
            proposal["files"].append({"path": "interpretation-evidence.json", "kind": "interpretation-evidence", "id": m["id"], "version": m["version"], "sha256": vc.hashed(root/"interpretation-evidence.json")})
        proposal["schemaVersion"] = version; vc.save(root/"proposal.json", proposal)
        return [e["ruleCode"] for e in server.v2.p3.validate_package(root)[0]]

    def codes(self, **kw):
        with tempfile.TemporaryDirectory() as t: return self.package(Path(t), **kw)

    def test_2_28_proposal_carries_exactly_one_manifest(self):
        self.assertEqual(self.codes(), [])
        self.assertEqual(self.codes(version="2.27.0"), ["schema"])  # a 2.27.0 proposal cannot list the kind
        self.assertEqual(self.codes(manifest=False), ["interpretation-evidence.cardinality"])
        self.assertEqual(self.codes(drop="interp-oracle-result"), ["interpretation-evidence.evidence"])

    def test_2_27_documents_travel_in_a_2_28_proposal(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)/"b"; shutil.copytree(R/"fixtures/attribution-rule/bundle", root)
            self.assertEqual(server.v2.p3.validate_package(root)[0], [])
            proposal = vc.load(root/"proposal.json"); proposal["schemaVersion"] = "2.28.0"; vc.save(root/"proposal.json", proposal)
            self.assertEqual([e["ruleCode"] for e in server.v2.p3.validate_package(root)[0]], ["interpretation-evidence.cardinality"])


if __name__ == "__main__":
    unittest.main()
