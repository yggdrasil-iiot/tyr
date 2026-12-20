"""P4-F D4a: SI14, SI15 and SI18 regressions on the D path (docs/P4-F-D4A-REGRESSION.md,
fixtures/solution-intake/regression-d4a/si-trace.json).

The D3a-2 and D3b tests check one adoption and one export on a fresh store. These tests check what happens around them:
a store opened again by a new Store object, rows and submissions that were there before, interruptions at each seam of
the adoption, and Bifrost on both sides of 2.29.0 support. Bifrost runs as a separate process (the gates jar of
test_ty02_publication); TYR_BIFROST_JAR_PRE229 names a jar built before 2.29.0 support. Without a jar those classes are
skipped with the reason.
"""
import hashlib, json, os, sqlite3, subprocess, tempfile, unittest, sys
from contextlib import closing
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server, publication as pub, interpretation_adoption as ia, interpretation_adoption_216 as ia216
import interpretation_evidence as ie, interpretation_sidecar as sc, sample_quality as sq
import test_p4f_submission229 as sub, test_ty02_publication as ty
import test_p4f_adoption216_api as api

PRE229 = Path(os.environ["TYR_BIFROST_JAR_PRE229"]) if os.environ.get("TYR_BIFROST_JAR_PRE229") else None
EARLIER_ONLY = {"earlier API behaviour kept"}  # the D path adds no route an earlier client calls
SCENARIO = {"id": "earlier-scene", "note": "a row written before any adoption"}


class Crash(Exception): pass


def sha(b): return hashlib.sha256(b).hexdigest()


def rows(store, sql):
    with closing(sqlite3.connect(store.path)) as c:
        try: return c.execute(sql).fetchall()
        except sqlite3.OperationalError: return None


def tables(store): return {n for n, in rows(store, "SELECT name FROM sqlite_master WHERE type='table'")}


def dump(store):
    with closing(sqlite3.connect(store.path)) as c: return sha("\n".join(c.iterdump()).encode("utf-8"))


def tree(folder): return {str(p.relative_to(folder)).replace("\\", "/"): sha(p.read_bytes()) for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def earlier_scenario(store):
    """A preview scenario row as an earlier editor left it (the table is the Store's own; the body is not re-checked)."""
    with closing(sqlite3.connect(store.path)) as c, c:
        c.execute("INSERT INTO preview_scenarios VALUES (?,?,?,?)", (SCENARIO["id"], 3, json.dumps(SCENARIO), "2026-12-01T00:00:00+00:00"))


def fault(module, at):
    def crash(point):
        if point == at: raise Crash(point)
    module._fault = crash


def no_fault():
    ia._fault = lambda point: None; ia216._fault = lambda point: None


def mapping(result): return next(g["id"] for g in result["record"]["generated"] if g["kind"] == "mapping-set")


class Reopen(unittest.TestCase):
    """SI14: a store opened again (a new Store on the same file, as after a restart) keeps what was there and adopts,
    replays and exports as the first one does."""
    def test_earlier_rows_survive_an_adoption_on_a_reopened_store(self):
        for name in ("g23-temp", "g211-recipe-a"):
            with self.subTest(name), tempfile.TemporaryDirectory() as t:
                store, request = api.setup(name, "none", {}, t); earlier_scenario(store)
                self.assertFalse({ia.ADOPTIONS, ia.EVIDENCE} & tables(store))  # nothing of D3a-2 until it is used
                before = store.read(); scenes = rows(store, "SELECT * FROM preview_scenarios")
                reopened = server.Store(store.path)
                status, code, result = api.call(reopened, request); self.assertEqual((status, code), (200, "ok"))
                after = reopened.read()
                self.assertEqual(after["revision"], before["revision"] + 1)
                self.assertEqual(rows(store, "SELECT * FROM preview_scenarios"), scenes)
                self.assertTrue({ia.ADOPTIONS, ia.EVIDENCE} <= tables(store))
                grown = set(ia216.SECTIONS.values()) | {ia.SECTION}
                for k, v in before["workspace"].items():
                    if k in grown: self.assertEqual(after["workspace"][k][:len(v)], v, k)  # earlier rows first, unchanged
                    else: self.assertEqual(after["workspace"][k], v, k)
                self.assertEqual(set(after["workspace"]) - set(before["workspace"]) - grown, set())

    def test_replay_and_export_after_reopening(self):
        with tempfile.TemporaryDirectory() as t:
            store, request = api.setup("g23-temp", "none", {}, t)
            _, _, first = api.call(store, request); s1 = Path(sub.export(store, first, id="s1")["path"])
            reopened = server.Store(store.path)
            status, code, again = api.call(reopened, request)
            self.assertEqual((status, code, again), (200, "ok", first))  # same result, no new revision
            self.assertEqual(reopened.read()["revision"], first["revision"])
            s2 = Path(sub.export(reopened, again, id="s2")["path"])
            self.assertEqual((s1/ie.MANIFEST_PATH).read_bytes(), (s2/ie.MANIFEST_PATH).read_bytes())
            self.assertEqual(json.loads((s2/"proposal.json").read_bytes())["schemaVersion"], "2.29.0")


    def test_a_sidecar_of_another_schema_refuses_the_adoption(self):
        """An older sidecar is migrated first and a newer one is left alone: either way the adoption writes nothing."""
        with tempfile.TemporaryDirectory() as t:
            store, request = api.setup("g23-temp", "none", {}, t); start = dump(store)
            for version, code in ((1, "sidecar.older"), (3, "sidecar.older"), (5, "sidecar.newer"), (sc.SCHEMA_VERSION, "ok")):
                with self.subTest(version), closing(sqlite3.connect(sc.path(store.path))) as c, c:
                    c.execute("UPDATE meta SET schema_version=?", (version,))
                if code == "ok": continue
                self.assertEqual(api.call(server.Store(store.path), request)[:2], (409, code))
                self.assertEqual(dump(store), start); self.assertFalse(ia.receipt_path(store, request["idempotencyKey"]).exists())
            self.assertEqual(api.call(server.Store(store.path), request)[:2], (200, "ok"))


class EarlierSubmissions(unittest.TestCase):
    """SI14: a 2.29.0 submission, once made, keeps its row and its folder bytes through later replays, refused exports,
    conflicts, sidecar removal and reopening."""
    def test_a_submission_is_kept_through_later_work(self):
        with tempfile.TemporaryDirectory() as t:
            store, request = api.setup("g211-recipe-a", "none", {}, t)
            _, _, result = api.call(store, request)
            s1 = Path(sub.export(store, result, id="s1")["path"])
            row = rows(store, "SELECT * FROM mapping_submissions WHERE id='s1'"); files = tree(s1)
            self.assertEqual(api.call(store, request)[:2], (200, "ok"))
            with self.assertRaises(server.Conflict): sub.export(store, result, id="s1")  # an id is used once
            with self.assertRaises(server.Conflict): sub.export(store, result, revision=result["revision"] - 1, id="s-stale")
            sc.path(store.path).unlink()
            s2 = Path(sub.export(server.Store(store.path), result, id="s2")["path"])
            sub.evidence_sql(store, f"UPDATE {ia.EVIDENCE} SET body=? WHERE role='plan'", b"{}\n")
            with self.assertRaisesRegex(ValueError, "Adoption evidence damaged"): sub.export(store, result, id="s3")
            self.assertEqual(rows(store, "SELECT * FROM mapping_submissions WHERE id='s1'"), row)
            self.assertEqual(tree(s1), files)
            self.assertEqual([r for r, in rows(store, "SELECT id FROM mapping_submissions ORDER BY id")], ["s1", "s2"])
            self.assertEqual((s1/ie.MANIFEST_PATH).read_bytes(), (s2/ie.MANIFEST_PATH).read_bytes())


class Interruptions(unittest.TestCase):
    """SI15: an adoption stopped at each seam (inside the save's transaction, after the commit, after the receipt) and
    then retried with the same request commits once and gives the same result as one that was never stopped."""
    def tearDown(self): no_fault()

    def retried(self, module, at, t):
        store, request = api.setup("g23-temp", "none", {}, t); before = store.read()["revision"]; start = dump(store)
        fault(module, at)
        with self.assertRaises(Crash): api.call(store, request)
        no_fault()
        stopped = {"revision": store.read()["revision"], "dump": dump(store), "receipt": ia.receipt_path(store, request["idempotencyKey"]).is_file()}
        status, code, result = api.call(store, request); self.assertEqual((status, code), (200, "ok"))
        self.assertEqual(result["revision"], before + 1); self.assertEqual(store.read()["revision"], before + 1)
        self.assertEqual(rows(store, f"SELECT COUNT(*) FROM {ia.ADOPTIONS}"), [(1,)])
        receipt = ia.receipt_path(store, request["idempotencyKey"])
        self.assertEqual(sha(receipt.read_bytes()), result["receiptSha256"])
        self.assertEqual(api.call(store, request)[2], result)
        receipt.write_bytes(b"{}\n")  # a receipt changed on disk is written again from the workspace commit
        self.assertEqual(api.call(store, request)[2], result); self.assertEqual(sha(receipt.read_bytes()), result["receiptSha256"])
        return start, stopped, before

    def test_a_crash_inside_the_save_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            start, stopped, before = self.retried(ia, "before-commit", t)
            self.assertEqual(stopped, {"revision": before, "dump": start, "receipt": False})

    def test_a_crash_after_the_commit(self):
        with tempfile.TemporaryDirectory() as t:
            _, stopped, before = self.retried(ia216, "after-commit", t)
            self.assertEqual((stopped["revision"], stopped["receipt"]), (before + 1, False))

    def test_a_crash_after_the_receipt(self):
        with tempfile.TemporaryDirectory() as t:
            _, stopped, before = self.retried(ia, "after-receipt", t)
            self.assertEqual((stopped["revision"], stopped["receipt"]), (before + 1, True))

    def test_a_retry_of_a_stopped_adoption_then_exports(self):
        with tempfile.TemporaryDirectory() as t:
            store, request = api.setup("g211-recipe-a", "none", {}, t)
            fault(ia216, "after-commit")
            with self.assertRaises(Crash): api.call(store, request)
            no_fault()
            _, _, result = api.call(store, request)
            folder = Path(sub.export(store, result)["path"])
            self.assertEqual(json.loads((folder/"proposal.json").read_bytes())["schemaVersion"], "2.29.0")


def java(jar, *args):
    p = subprocess.run(["java", "-jar", str(jar), *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert p.returncode in (0, 1), p.stderr
    return p.returncode, json.loads(p.stdout)


class World:
    """A D3a-2 adoption and a Bifrost registry whose policy lets 'proposer' publish and 'approver' approve on line1
    (test_p4f_d0_adoption.World, with the D3a-2 store), served by the given jar."""
    def __init__(self, tmp, name, jar):
        self.tmp = Path(tmp); self.jar = jar; self.store, request = api.setup(name, "none", {}, self.tmp/"workspace")
        _, _, self.result = api.call(self.store, request)
        self.reg = self.tmp/"registry"; self.keys = self.tmp/"keys"; (self.reg/"identity").mkdir(parents=True)
        lines = [java(jar, "identity", "keygen", who, "--out", self.keys)[1] for who in ("proposer", "approver")]
        (self.reg/"identity/authorized-keys.jsonl").write_text("".join(json.dumps(v) + "\n" for v in lines), encoding="utf-8")
        rules = [{"id": "p", "principal": "proposer", "action": "publish", "target": "mapping-publication", "kind": "mapping-release", "ref": sub.STREAM},
                 {"id": "a", "principal": "approver", "action": "approve", "target": "mapping-publication", "kind": "mapping-release", "ref": sub.STREAM}]
        (self.reg/"identity/activation-policy.json").write_text(json.dumps({"version": "1.0.0", "default": "deny", "rules": rules}), encoding="utf-8")
        self.adapter = pub.Adapter(jar, self.reg); self.revision = {}

    def export(self, id):
        r = sub.export(self.store, self.result, id=id, adapter=self.adapter); self.revision[id] = r["submissionRevision"]; return r

    def refresh(self, id, store=None):
        r = pub.refresh(store or self.store, {"id": id, "submissionRevision": self.revision[id]}, server.Conflict, self.adapter)
        self.revision[id] = r["submissionRevision"]; return r

    def approve(self, folder, approval):
        return java(self.jar, "mapping", "approve", self.reg, folder, approval, "--by", "proposer", "--by-key", self.keys/"proposer.key",
                    "--approved-by", "approver", "--approved-by-key", self.keys/"approver.key")

    def publish(self, folder, release, approval): return java(self.jar, "mapping", "publish", self.reg, folder, release, "1.0.0", "--approval", approval)

    def status(self): return java(self.jar, "mapping", "status", self.reg, sub.STREAM)[1]


class BeforeSupport(unittest.TestCase):
    """SI18: a Bifrost built before 2.29.0 support refuses the D3b proposal: its check does not accept it, and it
    neither approves nor publishes it."""
    def setUp(self):
        if PRE229 is None or not PRE229.is_file(): self.skipTest("TYR_BIFROST_JAR_PRE229 not set to a Bifrost jar built before 2.29.0 support")

    def test_the_proposal_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            w = World(t, "g23-temp", PRE229); r = w.export("d4a-s1"); folder = Path(r["path"])
            v = w.refresh("d4a-s1")["validation"]
            self.assertFalse(v["accepted"], v); self.assertEqual([f["ruleCode"] for f in v["findings"]], ["mapping.schema-capability"], v["findings"])
            rc, ap = w.approve(folder, "approval-d4a"); self.assertEqual(rc, 1, ap); self.assertNotEqual(ap.get("kind"), "mapping-approval")
            rc, rel = w.publish(folder, "rel-d4a", "approval-d4a"); self.assertEqual(rc, 1, rel)
            self.assertEqual(w.status()["release"], None); self.assertFalse((w.reg/"mappings/releases/rel-d4a").exists())


class AfterSupport(unittest.TestCase):
    """SI18: after support, the approval and publication rules of earlier proposals hold for a 2.29.0 proposal: bytes
    changed after approval are not published, a release is not published twice, and the published release survives a
    reopened store and later workspace changes."""
    def setUp(self):
        if not ty.JAR.is_file(): self.skipTest(f"Bifrost gates jar not found at {ty.JAR}: set TYR_BIFROST_JAR to a 2.29.0-capable jar")

    def test_changed_after_approval_is_not_published(self):
        with tempfile.TemporaryDirectory() as t:
            w = World(t, "g23-temp", ty.JAR); r = w.export("d4a-s1"); folder = Path(r["path"])
            self.assertTrue(w.refresh("d4a-s1")["validation"]["accepted"])
            rc, ap = w.approve(folder, "approval-d4a"); self.assertEqual((rc, ap["kind"]), (0, "mapping-approval"), ap)
            target = folder/ie.MANIFEST_PATH; target.write_bytes(target.read_bytes().replace(b"}", b" }", 1))
            rc, body = w.publish(folder, "rel-d4a", "approval-d4a")
            self.assertEqual((rc, body["kind"], body["accepted"]), (1, "mapping-refusal", False), body)
            self.assertIn("bundle.digest:" + ie.MANIFEST_PATH, body["error"])
            s = w.status(); self.assertEqual((s["head"], s["release"]), (None, None))
            with self.assertRaisesRegex(ValueError, "Submission file digest mismatch"): w.refresh("d4a-s1")

    def test_a_published_release_is_kept(self):
        with tempfile.TemporaryDirectory() as t:
            w = World(t, "g211-recipe-a", ty.JAR); r = w.export("d4a-s1"); folder = Path(r["path"])
            w.refresh("d4a-s1"); w.approve(folder, "approval-d4a")
            rc, rel = w.publish(folder, "rel-d4a", "approval-d4a"); self.assertEqual(rc, 0, rel)
            payload = w.reg/"mappings/releases/rel-d4a/1.0.0/payload"; published = tree(payload)
            rc, again = w.publish(folder, "rel-d4a", "approval-d4a"); self.assertEqual(rc, 1, again)  # one release, once
            snap = w.store.read(); ws = snap["workspace"]; ws["targets"][0]["label"] = "renamed after publication"
            w.store.save(snap["revision"], ws)
            reopened = server.Store(w.store.path)
            self.assertEqual(w.refresh("d4a-s1", reopened)["publicationState"], "published")
            self.assertEqual(tree(payload), published); self.assertEqual(ty.inventory_digest(payload), r["bundleSha256"])
            listed = pub.listing(reopened, w.adapter)["submissions"]
            self.assertEqual([(x["id"], x["stale"]) for x in listed], [("d4a-s1", True)])  # kept, marked as older than the workspace


class Trace(unittest.TestCase):
    """si-trace.json names only tests and cases that exist, and every clause has a reference on the D path."""
    def test_every_reference_exists(self):
        import importlib
        trace = json.loads((R/"fixtures/solution-intake/regression-d4a/si-trace.json").read_text(encoding="utf-8"))
        clauses = [(r["si"], r["clause"]) for r in trace["rows"]]
        self.assertEqual(len(clauses), len(set(clauses))); self.assertEqual({si for si, _ in clauses}, {"SI14", "SI15", "SI18"})
        for row in trace["rows"]:
            for ref in row["refs"]:
                with self.subTest(row["clause"], ref=ref):
                    self.assertIn(ref["stage"], ("earlier", "d"))
                    if "test" in ref:
                        path, name = ref["test"].split("::"); cls, method = name.split(".")
                        self.assertTrue(path.startswith("scripts/") and (R/path).is_file())
                        self.assertTrue(callable(getattr(getattr(importlib.import_module(Path(path).stem), cls), method)))
                    else:
                        path, case = ref["case"].split("#")
                        doc = json.loads((R/path).read_text(encoding="utf-8"))
                        self.assertIn(case, [c.get("id") or c.get("case") for c in doc["cases"]])
            with self.subTest(row["clause"]):
                self.assertTrue(any(r["stage"] == "d" for r in row["refs"]) or row["clause"] in EARLIER_ONLY)
        d4a = {r["test"].split("::")[1] for row in trace["rows"] for r in row["refs"] if r.get("d4a")}
        mine = {f"{c.__name__}.{m}" for c in (Reopen, EarlierSubmissions, Interruptions, BeforeSupport, AfterSupport)
                for m in dir(c) if m.startswith("test_")}
        self.assertEqual(d4a, mine)


if __name__ == "__main__":
    unittest.main()
