"""P4-F D0 step 3: explicit adoption of the Line1/Counter endpoint (D0 interim storage), the forced 2.28.0 manifest,
and the E02 gate's verdict mechanism.

The adoption input is the D0 fixture set: Mimir's documents (fixtures/mi02/valid), Mimir's external input manifest
(fixtures/p4f-d0-adoption/mimir-input-manifest.json, a byte copy of Mimir fixtures/p2/mi02/input-manifest.json at
a4ea7481), the editor documents, oracle result and wire documents of fixtures/p4f-d0. The workspace is
fixtures/p4f-d0/workspace.json saved into a fresh store (revision 2), the workspace the plan pins.

The Bifrost tests use the gates jar of test_ty02_publication (TYR_BIFROST_JAR, else ../bifrost/gates/target/
bifrost-gates.jar) and are skipped, with the reason, only when no jar is there. A jar without 2.28.0 support fails them.
The E02 gate (scripts/e02_gate.py) imports request() and World from here.
"""
import base64, copy, hashlib, json, shutil, sqlite3, sys, tempfile, unittest
from contextlib import closing, redirect_stdout
import io
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server, publication as pub, interpretation_adoption as ia, sample_quality as sq, validate_contracts as vc
import test_ty02_publication as ty
import p4f_d0_fixtures as fx
import e02_gate

D0 = R/"fixtures/p4f-d0"
MI02 = R/"fixtures/mi02/valid"
INPUT_MANIFEST = R/"fixtures/p4f-d0-adoption/mimir-input-manifest.json"
WIRE = {"sourceDefinition": "source-definition.json", "semanticDefinition": "semantic-definition.json",
        "targetInstance": "target-instance.json", "mappingSet": "mapping-set.json"}
MAPPING_SET = "d0-line1-counter-mapping"
STREAM = "line1"


def sha(b): return hashlib.sha256(b).hexdigest()


def b64(raw): return base64.b64encode(raw).decode()


def request(mimir=MI02, input_manifest=None, key="d0-line1-counter", revision=2, change=None):
    """An adoption request from the bytes of the Mimir documents in `mimir`, the external input manifest bytes and the
    D0 editor, oracle and wire fixtures. `change(files)` may replace any raw file before encoding."""
    files = {r: (Path(mimir)/f"{f}.json").read_bytes() for r, f in (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile"))}
    files["input-manifest"] = input_manifest if input_manifest is not None else INPUT_MANIFEST.read_bytes()
    for name in ("assessment", "semantic-context", "generation-contract", "plan"): files[name] = (D0/f"editor/{name}.json").read_bytes()
    for i in range(1, 6): files[f"decision-{i}"] = (D0/f"editor/decision-{i}.json").read_bytes()
    files["oracle-result"] = (D0/"oracle/result.json").read_bytes()
    for k, f in WIRE.items(): files["wire." + k] = (D0/"wire"/f).read_bytes()
    if change: change(files)
    return {"idempotencyKey": key, "revision": revision,
            "mimir": {r: b64(files[r]) for r in ("snapshot", "bundle", "profile")}, "inputManifest": b64(files["input-manifest"]),
            "editor": {"assessment": b64(files["assessment"]), "decisions": [b64(files[f"decision-{i}"]) for i in range(1, 6)],
                       "semanticContext": b64(files["semantic-context"]), "generationContract": b64(files["generation-contract"]),
                       "conversionPlan": b64(files["plan"])},
            "oracleResult": b64(files["oracle-result"]), "wire": {k: b64(files["wire." + k]) for k in WIRE}}


def fresh_store(folder):
    """An empty store migrated to workspace 2.0 (revision 1), then the D0 workspace saved (revision 2)."""
    store = server.Store(Path(folder)/"editor.sqlite3"); store.migrate(0, {}); store.save(1, vc.load(D0/"workspace.json"))
    return store


def tables(store):
    with closing(sqlite3.connect(store.path)) as c: return {n for n, in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


class World:
    """A fresh D0 store and a Bifrost registry whose policy lets 'proposer' publish and 'approver' approve on line1
    (as test_ty02_publication.World, with the D0 workspace)."""
    def __init__(self, tmp):
        assert ty.JAR.is_file(), f"BLOCKED: Bifrost gates jar not found at {ty.JAR}"
        self.tmp = Path(tmp); self.store = fresh_store(self.tmp)
        self.reg = self.tmp/"registry"; self.keys = self.tmp/"keys"; (self.reg/"identity").mkdir(parents=True)
        lines = [ty.java("identity", "keygen", who, "--out", self.keys)[1] for who in ("proposer", "approver")]
        (self.reg/"identity/authorized-keys.jsonl").write_text("".join(json.dumps(v) + "\n" for v in lines), encoding="utf-8")
        rules = [{"id": "p", "principal": "proposer", "action": "publish", "target": "mapping-publication", "kind": "mapping-release", "ref": STREAM},
                 {"id": "a", "principal": "approver", "action": "approve", "target": "mapping-publication", "kind": "mapping-release", "ref": STREAM}]
        (self.reg/"identity/activation-policy.json").write_text(json.dumps({"version": "1.0.0", "default": "deny", "rules": rules}), encoding="utf-8")
        self.adapter = pub.Adapter(ty.JAR, self.reg); self.revision = {}

    def export(self, id, revision):
        r = pub.export(self.store, {"revision": revision, "id": id, "streamId": STREAM, "proposedBy": "proposer", "mappingSetIds": [MAPPING_SET],
                                    "includeWrites": False}, server.Conflict, server.build_package, self.adapter)
        self.revision[id] = r["submissionRevision"]; return r

    def refresh(self, id):
        r = pub.refresh(self.store, {"id": id, "submissionRevision": self.revision[id]}, server.Conflict, self.adapter)
        self.revision[id] = r["submissionRevision"]; return r

    def approve(self, folder, approval):
        return ty.java("mapping", "approve", self.reg, folder, approval, "--by", "proposer", "--by-key", self.keys/"proposer.key",
                       "--approved-by", "approver", "--approved-by-key", self.keys/"approver.key")

    def publish(self, folder, release, approval): return ty.java("mapping", "publish", self.reg, folder, release, "1.0.0", "--approval", approval)

    def status(self): return ty.java("mapping", "status", self.reg, STREAM)[1]


class Interrupted(Exception): pass


def damage(store, role):
    """One byte added to a stored evidence body; its stored SHA-256 stays."""
    with store.connect() as c:
        body, = c.execute(f"SELECT body FROM {ia.EVIDENCE} WHERE role=?", (role,)).fetchone()
        c.execute(f"UPDATE {ia.EVIDENCE} SET body=? WHERE role=?", (bytes(body) + b" ", role))


class Adoption(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.store = fresh_store(self.tmp.name)

    def tearDown(self):
        ia._fault = lambda point: None; self.tmp.cleanup()

    def fault(self, at):
        def f(point):
            if point == at: raise Interrupted(point)
        ia._fault = f

    def test_adoption_commits_once_with_its_evidence(self):
        before = self.store.read(); r = ia.adopt(self.store, request(), server.Conflict); after = self.store.read()
        self.assertEqual((before["revision"], r["revision"], after["revision"]), (2, 3, 3))
        self.assertEqual(r["workspaceSha256"], sq.digest(after["workspace"]))
        plan = ii_load("editor/plan.json")
        rec = after["workspace"][ia.SECTION][0]; self.assertEqual(rec, r["record"])
        self.assertEqual((rec["storage"], rec["recordVersion"], rec["idempotencyKey"]), ("d0-interim", "1.0.0", "d0-line1-counter"))
        self.assertEqual(rec["before"], {"revision": 2, "workspaceSha256": plan["body"]["workspace"]["sha256"]})
        self.assertEqual(rec["after"], {"revision": 3})
        self.assertEqual(rec["plan"]["digest"], plan["digest"]); self.assertEqual(rec["plan"]["sha256"], sha((D0/"editor/plan.json").read_bytes()))
        self.assertEqual({k: v["sha256"] for k, v in rec["mimir"].items()},
                         {r_: sha((MI02/f"{f}.json").read_bytes()) for r_, f in (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile"))})
        self.assertEqual(rec["inputManifest"]["sha256"], fx.MIMIR_INPUT_MANIFEST_SHA256)
        self.assertEqual([g["sha256"] for g in rec["generated"]], [sha((D0/"wire"/f).read_bytes()) for f in WIRE.values()])
        w = after["workspace"]; src = w["sources"][0]
        self.assertIn("Adopted from interpretation snapshot p2/mi02/snapshot", src["note"]); self.assertIn("interpretation-evidence manifest", src["note"])
        self.assertEqual(src["definition"], vc.load(D0/"wire/source-definition.json"))
        before_w = copy.deepcopy(before["workspace"]); w_ = copy.deepcopy(w); del w_[ia.SECTION]
        before_w["sources"][0]["note"] = src["note"]; self.assertEqual(w_, before_w)  # only the note and the section change
        with self.store.connect() as c: stored = ia.stored(c)["d0-line1-counter"]
        self.assertEqual(len(stored["files"]), 14); self.assertEqual(stored["record"], rec)
        self.assertEqual((stored["afterRevision"], stored["afterWorkspaceSha256"]), (3, r["workspaceSha256"]))
        self.assertTrue(ia.receipt_path(self.store, "d0-line1-counter").is_file())

    def test_same_key_same_request_returns_the_same_result_without_a_revision(self):
        r = ia.adopt(self.store, request(), server.Conflict)
        receipt = ia.receipt_path(self.store, "d0-line1-counter").read_bytes()
        self.assertEqual(ia.adopt(self.store, request(), server.Conflict), r)
        self.assertEqual(ia.adopt(self.store, request(revision=3), server.Conflict), r)  # the revision is a precondition, not the request
        self.assertEqual(self.store.read()["revision"], 3)
        self.assertEqual(ia.receipt_path(self.store, "d0-line1-counter").read_bytes(), receipt)

    def test_same_key_different_request_conflicts(self):
        ia.adopt(self.store, request(), server.Conflict)
        other = request(change=lambda f: f.__setitem__("input-manifest", f["input-manifest"] + b" "))
        with self.assertRaisesRegex(server.Conflict, "different adoption request"): ia.adopt(self.store, other, server.Conflict)
        self.assertEqual(self.store.read()["revision"], 3)

    def test_stale_revision_and_changed_pins_are_refused(self):
        with self.assertRaisesRegex(server.Conflict, "workspace changed"): ia.adopt(self.store, request(revision=1), server.Conflict)
        snap = self.store.read(); w = snap["workspace"]; w["equipment"][0]["label"] = "Line1 (renamed)"; self.store.save(2, w)
        with self.assertRaises(ia.Refused) as e: ia.adopt(self.store, request(revision=3), server.Conflict)
        self.assertEqual(e.exception.code, "adoption.workspace-changed")
        self.assertNotIn(ia.SECTION, self.store.read()["workspace"]); self.assertEqual(self.store.read()["revision"], 3)

    def test_refusals_carry_one_code(self):
        def code(change):
            with self.assertRaises(ia.Refused) as e: ia.adopt(self.store, request(change=change), server.Conflict)
            return e.exception.code
        tampered = lambda f: f.__setitem__("snapshot", f["snapshot"].replace(b'"Line1/Counter"', b'"Line1/Counter2"', 1))
        self.assertEqual(code(tampered), "digest.mismatch")  # check_pinned: a body change under the declared digest
        other_input = json.loads(INPUT_MANIFEST.read_bytes()); other_input["sha256"] = "0" * 64
        self.assertEqual(code(lambda f: f.__setitem__("input-manifest", json.dumps(other_input).encode())), "adoption.input-manifest")
        self.assertEqual(code(lambda f: f.__setitem__("decision-1", f["decision-2"])), "adoption.decision-order")
        mode = lambda f: f.__setitem__("wire.sourceDefinition", f["wire.sourceDefinition"].replace(b"Line1/Counter", b"Line1/Mode"))
        self.assertEqual(code(mode), "pin.wire-mismatch")
        self.assertEqual(self.store.read()["revision"], 2); self.assertNotIn(ia.ADOPTIONS, tables(self.store))

    def test_a_crash_before_commit_leaves_nothing(self):
        self.fault("before-commit")
        with self.assertRaises(Interrupted): ia.adopt(self.store, request(), server.Conflict)
        snap = self.store.read(); self.assertEqual(snap["revision"], 2); self.assertNotIn(ia.SECTION, snap["workspace"])
        self.assertFalse({ia.ADOPTIONS, ia.EVIDENCE} & tables(self.store))
        self.assertFalse(ia.receipt_path(self.store, "d0-line1-counter").exists())
        ia._fault = lambda point: None
        self.assertEqual(ia.adopt(self.store, request(), server.Conflict)["revision"], 3)

    def test_a_crash_after_commit_is_recovered_by_retrying(self):
        self.fault("after-commit")
        with self.assertRaises(Interrupted): ia.adopt(self.store, request(), server.Conflict)
        self.assertEqual(self.store.read()["revision"], 3); self.assertFalse(ia.receipt_path(self.store, "d0-line1-counter").exists())
        ia._fault = lambda point: None
        r = ia.adopt(self.store, request(), server.Conflict)
        self.assertEqual((r["revision"], self.store.read()["revision"]), (3, 3)); self.assertTrue(ia.receipt_path(self.store, "d0-line1-counter").is_file())

    def test_a_crash_after_the_receipt_is_recovered_and_the_receipt_is_regenerated(self):
        self.fault("after-receipt")
        with self.assertRaises(Interrupted): ia.adopt(self.store, request(), server.Conflict)
        path = ia.receipt_path(self.store, "d0-line1-counter"); first = path.read_bytes()
        ia._fault = lambda point: None
        r = ia.adopt(self.store, request(), server.Conflict); path.unlink()
        self.assertEqual(ia.adopt(self.store, request(), server.Conflict), r); self.assertEqual(path.read_bytes(), first)
        self.assertEqual(r["receiptSha256"], sha(first)); self.assertEqual(self.store.read()["revision"], 3)

    def test_damaged_evidence_is_reported_not_dropped(self):
        ia.adopt(self.store, request(), server.Conflict); path = ia.receipt_path(self.store, "d0-line1-counter"); path.unlink()
        damage(self.store, "oracle-result")
        with self.store.connect() as c: row = ia.stored(c)["d0-line1-counter"]
        self.assertEqual((row["damaged"], len(row["files"]), "oracle-result" in row["files"]), (["oracle-result"], 13, False))
        with self.assertRaises(ia.Refused) as e: ia.adopt(self.store, request(), server.Conflict)
        self.assertEqual(e.exception.code, "adoption.evidence-damaged"); self.assertIn("oracle-result", str(e.exception))
        self.assertFalse(path.exists())  # no receipt that leaves the damaged evidence out
        self.assertEqual(self.store.read()["revision"], 3)

    def test_records_are_immutable_and_only_an_adoption_adds_one(self):
        ia.adopt(self.store, request(), server.Conflict); snap = self.store.read()
        dropped = copy.deepcopy(snap["workspace"]); del dropped[ia.SECTION]
        with self.assertRaisesRegex(server.Invalid, "immutable"): self.store.save(3, dropped)
        changed = copy.deepcopy(snap["workspace"]); changed[ia.SECTION][0]["mappingId"] = "other"
        with self.assertRaisesRegex(server.Invalid, "immutable"): self.store.save(3, changed)
        forged = copy.deepcopy(snap["workspace"]); forged[ia.SECTION][0]["storage"] = "sidecar"
        with self.assertRaisesRegex(server.Invalid, "invalid record"): self.store.save(3, forged)
        self.assertEqual(self.store.read()["revision"], 3)

    def test_an_old_database_gets_nothing_until_adoption_is_used(self):
        with tempfile.TemporaryDirectory() as t:
            store = server.Store(Path(t)/"old.sqlite3"); store.migrate(0, {}); store.save(1, vc.load(ty.WORKSPACE))
            store.read(); pub.listing(store, pub.Adapter())
            pub.export(store, {"revision": 2, "id": "s1", "streamId": STREAM, "proposedBy": "proposer", "mappingSetIds": ["mixer1-mapping"], "includeWrites": False},
                       server.Conflict, server.build_package, pub.Adapter())
            self.assertFalse({ia.ADOPTIONS, ia.EVIDENCE} & tables(store)); self.assertNotIn(ia.SECTION, store.read()["workspace"])
            self.assertFalse(store.path.with_suffix(".adoptions").exists())


def ii_load(rel): return json.loads((D0/rel).read_bytes())


class ForcedManifest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.store = fresh_store(self.tmp.name)
        ia.adopt(self.store, request(), server.Conflict)

    def tearDown(self): self.tmp.cleanup()

    def export(self, id="s1", revision=3):
        return pub.export(self.store, {"revision": revision, "id": id, "streamId": STREAM, "proposedBy": "proposer", "mappingSetIds": [MAPPING_SET],
                                       "includeWrites": False}, server.Conflict, server.build_package, pub.Adapter())

    def submissions(self):
        root = self.store.path.resolve().with_suffix(".submissions")
        with self.store.connect() as c: rows = c.execute("SELECT COUNT(*) FROM mapping_submissions").fetchone()[0]
        return rows, sorted(p.name for p in root.iterdir()) if root.exists() else []

    def test_export_builds_a_2_28_proposal_with_the_manifest(self):
        r = self.export(); folder = Path(r["path"]); p = vc.load(folder/"proposal.json")
        self.assertEqual((p["schemaVersion"], r["preflightFindings"]), ("2.28.0", []))
        m = vc.load(folder/ia.MANIFEST_PATH); example = vc.load(D0/"wire-2.28.0/interpretation-evidence.json")
        state = self.store.read()["workspace"]; sub = vc.load(folder/"submission.json")
        self.assertEqual(m["submissionWorkspaceSha256"], sub["workspaceSha256"]); self.assertEqual(sub["workspaceSha256"], sq.digest(state))
        self.assertNotEqual(m["submissionWorkspaceSha256"], m["planWorkspace"]["sha256"])
        self.assertEqual(m["planWorkspace"], ii_load("editor/plan.json")["body"]["workspace"])
        strip = lambda d: {k: v for k, v in d.items() if k not in ("id", "submissionWorkspaceSha256", "equivalence")}
        self.assertEqual(strip(m), strip(example))  # the builder writes what the example manifest (and Bifrost's fixture) states
        self.assertEqual({k: v for k, v in m["equivalence"].items() if k != "oracleSource"}, {k: v for k, v in example["equivalence"].items() if k != "oracleSource"})
        arts = [vc.load(folder/e["path"]) for e in p["files"] if e["kind"] == "evidence-artifact" and e["id"].startswith("interp-")]
        self.assertEqual(len(arts), 14); self.assertEqual({a["schemaVersion"] for a in arts}, {"1.1.0"})
        self.assertEqual({a["id"]: a["file"]["mediaType"] for a in arts}["interp-oracle-result"], "application/vnd.yggdrasil.tyr.oracle-result+json")
        note = (folder/"data/manual-0.txt").read_text(encoding="utf-8")
        self.assertIn("Adopted from interpretation snapshot", note); self.assertIn("not a manual review", note)

    def test_build_without_the_stored_evidence_is_refused_before_building(self):
        state = self.store.read()["workspace"]; folder = Path(self.tmp.name)/"manual"
        with self.assertRaisesRegex(ValueError, "travel only in a 2.28.0 proposal"):
            pub.build(state, folder, "manual", STREAM, "proposer", None, [MAPPING_SET], False, server.build_package)
        self.assertFalse(folder.exists())

    def test_missing_evidence_rows_refuse_the_export(self):
        with self.store.connect() as c: c.execute(f"DELETE FROM {ia.EVIDENCE} WHERE role='oracle-result'")
        with self.assertRaisesRegex(ValueError, "evidence missing or stale"): self.export()
        self.assertEqual(self.submissions(), (0, []))

    def test_damaged_evidence_rows_refuse_the_export_by_name(self):
        damage(self.store, "decision-1")
        with self.assertRaisesRegex(ValueError, "evidence damaged: the stored bytes of decision-1 no longer match"): self.export()
        self.assertEqual(self.submissions(), (0, []))

    def test_an_adopted_document_changed_after_adoption_is_refused(self):
        snap = self.store.read(); w = snap["workspace"]; w["targets"][0]["label"] = "renamed after adoption"; self.store.save(3, w)
        with self.assertRaisesRegex(ValueError, "changed since adoption"): self.export(revision=4)
        self.assertEqual(self.submissions(), (0, []))

    def test_selections_without_adopted_documents_are_unchanged(self):
        """Same workspace and selection, built with and without the adoption tables present: identical bytes; the
        workspace without the section exports a 2.7.0 proposal with no interpretation file."""
        with tempfile.TemporaryDirectory() as t:
            plain = vc.load(D0/"workspace.json"); a, b = Path(t)/"a", Path(t)/"b"
            pub.build(plain, a, "s", STREAM, "proposer", None, [MAPPING_SET], False, server.build_package)
            with self.store.connect() as c: ev = ia.stored(c)
            pub.build(plain, b, "s", STREAM, "proposer", None, [MAPPING_SET], False, server.build_package, adoption_evidence=ev)
            files = lambda f: {p.relative_to(f).as_posix(): p.read_bytes() for p in f.rglob("*") if p.is_file()}
            self.assertEqual(files(a), files(b))
            self.assertEqual(vc.load(a/"proposal.json")["schemaVersion"], "2.7.0"); self.assertFalse(any("interp" in k for k in files(a)))


class BifrostReceives(unittest.TestCase):
    """The builder's 2.28.0 output through Bifrost's own receiving check (the gates jar as a separate process)."""
    def setUp(self):
        if not ty.JAR.is_file(): self.skipTest(f"Bifrost gates jar not found at {ty.JAR}: set TYR_BIFROST_JAR to a 2.28.0-capable jar")

    def test_validate_approve_publish(self):
        with tempfile.TemporaryDirectory() as t:
            w = World(t); ia.adopt(w.store, request(), server.Conflict)
            r = w.export("d0-s1", 3); folder = Path(r["path"])
            v = w.refresh("d0-s1")["validation"]
            self.assertTrue(v["accepted"], v["findings"]); self.assertEqual((v["proposalSha256"], v["bundleSha256"]), (r["proposalSha256"], r["bundleSha256"]))
            rc, ap = w.approve(folder, "approval-d0"); self.assertEqual((rc, ap["kind"]), (0, "mapping-approval"), ap)
            rc, rel = w.publish(folder, "rel-d0", "approval-d0"); self.assertEqual(rc, 0, rel)
            payload = w.reg/"mappings/releases/rel-d0/1.0.0/payload"
            self.assertEqual(ty.inventory_digest(payload), r["bundleSha256"]); self.assertEqual(w.refresh("d0-s1")["publicationState"], "published")
            self.assertTrue((payload/ia.MANIFEST_PATH).is_file())


class Gate(unittest.TestCase):
    """The E02 verdict and its known-blocked mechanism, kept although the list is now empty."""
    def verdict(self, g, known):
        with redirect_stdout(io.StringIO()): return e02_gate.verdict(g, known)[:2]

    def gate(self, *cases):
        g = e02_gate.Gate()
        for cid, status, reason in cases:
            g.cases.append({"caseId": cid, "chain": "t", "status": status, "expected": None, "actual": None, "inputHashes": {},
                            "skipReason": reason if status == "BLOCKED" else None, "failReason": reason if status == "FAIL" else None, "durationMs": 0})
        return g

    def test_cases_are_registered_once_and_nothing_is_known_blocked(self):
        self.assertEqual(len(e02_gate.CASES), len(set(e02_gate.CASES)))
        for cid in e02_gate.XLINK_CASES: self.assertIn(cid, e02_gate.CASES)
        self.assertIn(e02_gate.XLINK, e02_gate.XLINK_CASES)
        self.assertEqual(json.loads(e02_gate.KNOWN.read_text(encoding="utf-8"))["cases"], [])

    def test_known_blocked_verdicts(self):
        known = {"cases": [{"caseId": "X", "reason": "r"}]}
        self.assertEqual(self.verdict(self.gate(("A", "PASS", None), ("X", "BLOCKED", "r")), known), (0, "PASS"))
        self.assertEqual(self.verdict(self.gate(("A", "PASS", None), ("X", "PASS", None)), known), (1, "FAIL"))  # listed but passing
        self.assertEqual(self.verdict(self.gate(("A", "PASS", None)), known), (1, "FAIL"))  # listed but never ran
        self.assertEqual(self.verdict(self.gate(("A", "BLOCKED", "missing")), {"cases": []}), (3, "BLOCKED"))
        self.assertEqual(self.verdict(self.gate(("A", "PASS", None)), {"cases": []}), (0, "PASS"))

    def test_the_input_manifest_copy_is_mimirs(self):
        raw = INPUT_MANIFEST.read_bytes(); self.assertEqual(sha(raw), fx.MIMIR_INPUT_MANIFEST_SHA256)
        s = json.loads((MI02/"interpretation-snapshot.json").read_bytes())
        m = json.loads(raw); self.assertEqual(s["body"]["inputManifest"], [{"artifactId": m["artifactId"], "sha256": m["sha256"]}])


if __name__ == "__main__":
    unittest.main()
