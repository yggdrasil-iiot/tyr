"""P4-F D3b: submission of one adopted 2.16.0 candidate as wire 2.29.0 (fixtures/solution-intake/submission-229/RULES.md).

Each case of cases.json adopts on a fresh workspace database and its sidecar (as the D3a-2 cases), changes what the case
names and exports the adopted mapping set; the result is compared with oracle.json, which an independent reviewer wrote
from the rules and fixtures alone. BifrostReceives sends both scenarios through Bifrost's own receiving check, approval
and publication (the gates jar as a separate process); it is skipped, with the reason, only when no jar is there.
"""
import hashlib, json, sqlite3, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server, publication as pub, interpretation_adoption as ia, interpretation_adoption_216 as ia216
import interpretation_evidence as ie, interpretation_sidecar as sc
import test_p4f_adoption216_api as api
import test_ty02_publication as ty

F = R/"fixtures/solution-intake/submission-229"
D1A = R/"fixtures/solution-intake/interpretation-evidence-2.29.0/valid"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = F/"oracle.json"
STREAM = "line1"
WIRE = ("source-definition", "value-graph", "semantic-definition", "target-instance", "mapping-set")
MEMBERS = ("kind", "schemaVersion", "mimir", "inputManifest", "endpoint", "closure", "captureScope", "exclusions", "scope", "editor",
           "planInputs", "planBasis", "status", "equivalence", "unconfirmed", "targets", "id", "adoption")
CODES = (("select the documents of one adoption", "export.one-adoption"), ("travel only in a 2.29.0 proposal", "export.no-evidence"),
         ("Adoption evidence missing or stale", "export.evidence-missing"), ("Adoption evidence damaged", "export.evidence-damaged"),
         ("Adopted documents travel together", "export.not-together"), ("changed since adoption", "export.document-changed"),
         ("manifest cannot be built", "export.manifest"))


def sha(b): return hashlib.sha256(b).hexdigest()


def code(e):
    for needle, c in CODES:
        if needle in str(e): return c
    return "unexpected: " + str(e)[:200]


def submissions(store):
    with closing(sqlite3.connect(store.path)) as c:
        try: return c.execute("SELECT COUNT(*) FROM mapping_submissions").fetchone()[0]
        except sqlite3.OperationalError: return 0


def adopted(name, tmp, key=None):
    """A D3a-2 case with change `none`: the store after one adoption, and the adoption's result."""
    store, request = api.setup(name, "none", {}, tmp)
    if key: request["idempotencyKey"] = key
    status, c, result = api.call(store, request)
    assert (status, c) == (200, "ok"), (status, c)
    return store, result


def export(store, result, revision=None, id="s1", adapter=None):
    mapping = next(g["id"] for g in result["record"]["generated"] if g["kind"] == "mapping-set")
    return pub.export(store, {"revision": result["revision"] if revision is None else revision, "id": id, "streamId": STREAM, "proposedBy": "proposer",
                              "mappingSetIds": [mapping], "includeWrites": False}, server.Conflict, server.build_package, adapter or pub.Adapter())


def evidence_sql(store, sql, *args):
    with closing(sqlite3.connect(store.path)) as c, c: c.execute(sql, args)


def run_case(case, tmp):
    name, ch = case["scenario"], case["change"]; op = ch["op"]
    store, result = adopted(name, tmp, ch["value"] if op == "key" else None)
    key = result["idempotencyKey"]; revision = None
    if op == "evidence-missing": evidence_sql(store, f"DELETE FROM {ia.EVIDENCE} WHERE idempotency_key=? AND role=?", key, ch["role"])
    if op == "evidence-damaged": evidence_sql(store, f"UPDATE {ia.EVIDENCE} SET body=? WHERE idempotency_key=? AND role=?", b"{}\n", key, ch["role"])
    if op == "relabel-target":
        snap = store.read(); w = snap["workspace"]; w["targets"][0]["label"] = ch["value"]; store.save(snap["revision"], w); revision = snap["revision"] + 1
    try: r = export(store, result, revision)
    except ValueError as e: return {"result": code(e), "submissions": submissions(store)}
    folder = Path(r["path"]); p = json.loads((folder/"proposal.json").read_bytes())
    m = json.loads((folder/ie.MANIFEST_PATH).read_bytes()); d1a = json.loads((D1A/name/ie.MANIFEST_PATH).read_bytes())
    return {"result": "ok", "submissions": submissions(store), "schemaVersion": p["schemaVersion"], "preflight": r["preflightFindings"],
            "wire": sorted([e["kind"], e["id"], e["version"], sha((folder/e["path"]).read_bytes())] for e in p["files"] if e["kind"] in WIRE),
            "carried": {q.stem: sha(q.read_bytes()) for q in sorted((folder/"data/interp").glob("*.json"))},
            "artifacts": sorted(e["id"] for e in p["files"] if e["kind"] == "evidence-artifact"),
            "manifest": {"id": m["id"], "adoption": {k: m["adoption"][k] for k in ("workspaceRevision", "idempotencyKey")},
                         "sameAsD1a": sorted(k for k in MEMBERS if k in m and m[k] == d1a.get(k))}}


class OracleCases(unittest.TestCase):
    def test_every_case_matches_the_oracle(self):
        expected = json.loads(ORACLE.read_text(encoding="utf-8"))["results"]
        self.assertEqual(set(expected), {c["case"] for c in CASES})
        for case in CASES:
            with self.subTest(case["case"]), tempfile.TemporaryDirectory() as t:
                self.assertEqual(run_case(case, t), expected[case["case"]])


class Submission(unittest.TestCase):
    def test_the_manifest_is_the_builders_from_the_stored_bytes(self):
        """The manifest equals the D1b builder's output for the stored evidence, the record's adoption values and the
        adopted bytes, and it does not read the sidecar: removing the sidecar after the adoption changes nothing."""
        for name in ("g23-temp", "g211-recipe-a"):
            with self.subTest(name), tempfile.TemporaryDirectory() as t:
                store, result = adopted(name, t)
                first = Path(export(store, result, id="s1")["path"])
                sc.path(store.path).unlink(); self.assertFalse(sc.path(store.path).exists())
                second = Path(export(store, result, id="s2")["path"])
                self.assertEqual((first/ie.MANIFEST_PATH).read_bytes(), (second/ie.MANIFEST_PATH).read_bytes())
                m = json.loads((first/ie.MANIFEST_PATH).read_bytes())
                self.assertEqual(m["adoption"], {"workspaceRevision": result["revision"], "workspaceSha256": result["workspaceSha256"],
                                                 "idempotencyKey": result["idempotencyKey"]})
                self.assertEqual({k: v for k, v in result["record"]["evidence"].items() if k == "plan"},
                                 {"plan": sha((first/"data/interp/interp-conversion-plan.json").read_bytes())})
                art = json.loads((first/"evidence/interp-snapshot.json").read_bytes())
                self.assertEqual(art["capturedAt"], result["record"]["adoptedAt"])

    def test_a_refused_export_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            store, result = adopted("g23-temp", t)
            evidence_sql(store, f"DELETE FROM {ia.EVIDENCE} WHERE role='run'")
            with self.assertRaisesRegex(ValueError, "missing or stale"): export(store, result)
            self.assertEqual(submissions(store), 0)
            self.assertFalse(store.path.resolve().with_suffix(".submissions").exists() and any(store.path.resolve().with_suffix(".submissions").iterdir()))

    def test_a_build_without_stored_rows_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            store, result = adopted("g23-temp", t); state = store.read()["workspace"]; folder = Path(t)/"manual"
            mapping = next(g["id"] for g in result["record"]["generated"] if g["kind"] == "mapping-set")
            with self.assertRaisesRegex(ValueError, "travel only in a 2.29.0 proposal"):
                pub.build(state, folder, "manual", STREAM, "proposer", None, [mapping], False, server.build_package)
            self.assertFalse(folder.exists())


class Refusals(unittest.TestCase):
    """Refusals the cases cannot reach through an export of one adopted mapping set."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.store, self.result = adopted("g23-temp", self.tmp.name)
        with self.store.connect() as c: self.evidence = ia.stored(c)
        self.record = self.result["record"]
        folder = Path(export(self.store, self.result)["path"]); p = json.loads((folder/"proposal.json").read_bytes())
        self.raw = {(e["kind"], e["id"], e["version"]): (folder/e["path"]).read_bytes() for e in p["files"]}

    def tearDown(self): self.tmp.cleanup()

    def carry(self, records=None, selected=None, raw=None, evidence=None):
        return ia.carry(self.store.read()["workspace"], records or [self.record], set(self.raw) if selected is None else selected,
                        raw or self.raw, self.evidence if evidence is None else evidence)

    def test_two_adoptions_in_one_selection(self):
        other = dict(self.record, idempotencyKey="other")
        with self.assertRaisesRegex(ValueError, "select the documents of one adoption"): self.carry(records=[self.record, other])

    def test_a_d0_record_with_a_2_0_0_record(self):
        with self.assertRaisesRegex(ValueError, "select the documents of one adoption"): self.carry(records=[{"recordVersion": "1.0.0"}, self.record])

    def test_an_adopted_document_left_out(self):
        selected = set(self.raw) - {next(k for k in self.raw if k[0] == "source-definition")}
        with self.assertRaisesRegex(ValueError, "travel together"): self.carry(selected=selected)

    def test_a_stored_role_not_in_the_record(self):
        ev = {k: dict(v, files=dict(v["files"], extra=b"x")) for k, v in self.evidence.items()}
        with self.assertRaisesRegex(ValueError, "missing or stale"): self.carry(evidence=ev)

    def test_a_stored_role_whose_bytes_are_not_the_records(self):
        ev = {k: dict(v, files=dict(v["files"], run=b"{}\n")) for k, v in self.evidence.items()}
        with self.assertRaisesRegex(ValueError, "missing or stale"): self.carry(evidence=ev)

    def test_a_stored_row_of_another_record(self):
        ev = {k: dict(v, record=dict(v["record"], adoptedAt="2000-01-01T00:00:00Z")) for k, v in self.evidence.items()}
        with self.assertRaisesRegex(ValueError, "missing or stale"): self.carry(evidence=ev)

    def test_a_builder_refusal(self):
        real = ie.assemble
        def refuse(*a, **k): raise sc.Refused(422, "evidence.plan-stale", "basis")
        ie.assemble = refuse
        try:
            with self.assertRaisesRegex(ValueError, r"manifest cannot be built \(evidence.plan-stale\)"): self.carry()
        finally: ie.assemble = real

    def test_the_builder_gets_only_the_adopted_documents(self):
        real = ie.assemble; seen = {}
        def spy(carried, plan_wire, wire, adoption, at):
            seen.update(wire=set(wire), adoption=adoption, at=at, decisions=len(carried["decisions"])); return real(carried, plan_wire, wire, adoption, at)
        ie.assemble = spy
        try: self.carry(raw={**self.raw, ("mapping-set", "unrelated", "1.0.0"): b"{}"}, selected=set(self.raw) | {("mapping-set", "unrelated", "1.0.0")})
        finally: ie.assemble = real
        self.assertEqual(seen["wire"], {(g["kind"], g["id"], g["version"]) for g in self.record["generated"]})
        self.assertEqual((seen["at"], seen["decisions"]), (self.record["adoptedAt"], sum(1 for r in self.record["evidence"] if r.startswith("decision-"))))
        self.assertEqual(seen["adoption"]["workspaceRevision"], self.result["revision"])


class BifrostReceives(unittest.TestCase):
    """Both scenarios through Bifrost's receiving check, approval and publication (test_p4f_d0_adoption.World)."""
    def setUp(self):
        if not ty.JAR.is_file(): self.skipTest(f"Bifrost gates jar not found at {ty.JAR}: set TYR_BIFROST_JAR to a 2.29.0-capable jar")

    def test_validate_approve_publish(self):
        import test_p4f_d0_adoption as d0
        for name in ("g23-temp", "g211-recipe-a"):
            with self.subTest(name), tempfile.TemporaryDirectory() as t:
                w = d0.World(t); w.store, result = adopted(name, Path(t)/"workspace")
                r = export(w.store, result, id="d3b-s1", adapter=w.adapter); w.revision["d3b-s1"] = r["submissionRevision"]; folder = Path(r["path"])
                v = w.refresh("d3b-s1")["validation"]
                self.assertTrue(v["accepted"], v["findings"]); self.assertEqual((v["proposalSha256"], v["bundleSha256"]), (r["proposalSha256"], r["bundleSha256"]))
                rc, ap = w.approve(folder, "approval-d3b"); self.assertEqual((rc, ap["kind"]), (0, "mapping-approval"), ap)
                rc, rel = w.publish(folder, "rel-d3b", "approval-d3b"); self.assertEqual(rc, 0, rel)
                payload = w.reg/"mappings/releases/rel-d3b/1.0.0/payload"
                self.assertEqual(ty.inventory_digest(payload), r["bundleSha256"]); self.assertEqual(w.refresh("d3b-s1")["publicationState"], "published")
                self.assertEqual(json.loads((payload/ie.MANIFEST_PATH).read_bytes())["schemaVersion"], "2.29.0")


if __name__ == "__main__":
    unittest.main()
