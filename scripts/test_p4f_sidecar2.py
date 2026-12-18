"""P4-F B1b: the interpretation sidecar, schema version 2 (decisions, assessments, backup, restore, migration).

The oracle (fixtures/solution-intake/sidecar-2/oracle.json) was written from the rules, the cases and the fixture
documents by a separate author who did not read the implementation. Each case runs on a fresh workspace database with a
real server; the harness operations of cases.json act on the files directly.
"""
import base64, json, shutil, sqlite3, sys, tempfile, threading, unittest
from contextlib import closing
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc, generate_sidecar_2 as gen
from test_p4f_sidecar1 import Editor, FILES

F = R/"fixtures/solution-intake"; S = F/"sidecar-2"
CASES = json.loads((S/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((S/"oracle.json").read_text(encoding="utf-8"))["cases"]}
ROUTE = {"start": "/api/interpretations-start", "import": "/api/interpretations-import", "decision": "/api/interpretations-decision",
         "assessment": "/api/interpretations-assessment", "backup": "/api/interpretations-backup",
         "restore": "/api/interpretations-restore", "migrate": "/api/interpretations-migrate"}


def raw_set(name): return {r: (F/CASES["sets"][name]/f).read_bytes() for r, f in FILES.items()}


def b64(raw): return base64.b64encode(raw).decode()


def digest_of(name): return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]


def view_set(s):
    return {"snapshotDigest": s["snapshot"]["digest"], "integrity": s["integrity"], "review": s["review"],
            "decisions": [d["digest"] for d in s["decisions"]],
            "assessments": [{"digest": a["digest"], "endpoint": a["endpoint"], "current": a["current"]} for a in s["assessments"]]}


def observe(op, code, reply):
    out = {"op": op, "http": code, "code": reply.get("code") if code != 200 else None}
    if code != 200: return out
    if op in ("status", "start", "migrate"):
        out["state"] = reply["state"]
        if reply["state"] == "ready": out.update(revision=reply["revision"], backupsCount=len(reply["backups"]), sets=[view_set(s) for s in reply["sets"]])
        elif "schemaVersion" in reply: out["schemaVersion"] = reply["schemaVersion"]
    elif op == "import": out.update(imported=reply["imported"], revision=reply["revision"])
    elif op == "decision": out.update(revision=reply["revision"], documentDigest=reply["document"]["digest"])
    elif op == "assessment": out.update(stored=reply["stored"], revision=reply["revision"], documentDigest=reply["document"]["digest"])
    elif op in ("backup", "restore"): out["revision"] = reply["revision"]
    return out


def tamper(p, sql_select, params):
    with closing(sqlite3.connect(p)) as c:
        h = c.execute(sql_select, params).fetchone()[0]
        body = bytearray(c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()[0]); body[-2] ^= 1
        for name, in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'blobs_%'").fetchall(): c.execute(f"DROP TRIGGER {name}")
        c.execute("UPDATE blobs SET body=? WHERE sha256=?", (bytes(body), h)); c.commit()


def run_case(case, tmp):
    db = Path(tmp)/"a"/"editor.sqlite3"; editor = Editor(db); seen = []; names = {}
    def backup_name(ref):
        if isinstance(ref, str): return ref
        if "fromStep" in ref: return names[ref["fromStep"]]
        return [p.name for p in sc.backups(db).iterdir() if p.name.startswith("v1-")][0]
    try:
        for i, step in enumerate(case["steps"]):
            op = step["op"]; p = sc.path(db); st = sc.status(db); sid = step.get("sidecarId", st.get("sidecarId", "none"))
            if op == "status": seen.append(observe(op, *editor.call("/api/interpretations")))
            elif op in ("start", "migrate"): seen.append(observe(op, *editor.call(ROUTE[op], {})))
            elif op in ROUTE:
                body = {"sidecarId": sid, "expectedRevision": step["expectedRevision"]}
                if op == "import": body.update(idempotencyKey=step["key"], files={r: b64(v) for r, v in raw_set(step["set"]).items()})
                if op in ("decision", "assessment"):
                    body.update(idempotencyKey=step["key"], snapshotDigest=digest_of(step["snapshot"]), document=b64((S/step["doc"]).read_bytes()))
                if op == "restore": body["backup"] = backup_name(step["backup"])
                code, reply = editor.call(ROUTE[op], body)
                if op == "backup" and code == 200: names[i] = reply["backup"]
                seen.append(observe(op, code, reply))
            else:
                if op == "create-v1": sc._create(editor.store, 1, [raw_set("kepware")])
                elif op == "set-schema-version":
                    with closing(sqlite3.connect(p)) as c: c.execute("UPDATE meta SET schema_version=?", (step["value"],)); c.commit()
                elif op == "move-pair":
                    editor.close(); new = Path(tmp)/"b"/"editor.sqlite3"; new.parent.mkdir()
                    shutil.copy2(db, new); shutil.copy2(p, sc.path(new)); db = new; editor = Editor(db)
                elif op == "tamper-set": tamper(p, "SELECT snapshot_sha256 FROM sets ORDER BY seq LIMIT 1 OFFSET ?", (step["set"],))
                elif op == "tamper-decision":
                    with closing(sqlite3.connect(p)) as c: d, = c.execute("SELECT snapshot_digest FROM sets ORDER BY seq LIMIT 1 OFFSET ?", (step["set"],)).fetchone()
                    tamper(p, "SELECT document_sha256 FROM decisions WHERE snapshot_digest=? ORDER BY seq LIMIT 1 OFFSET ?", (d, step["position"]))
                elif op == "garble-backup": (sc.backups(db)/backup_name(step["backup"])).write_bytes(b"not a sqlite database".ljust(64, b"."))
                elif op == "tamper-backup-set": tamper(sc.backups(db)/backup_name(step["backup"]), "SELECT snapshot_sha256 FROM sets ORDER BY seq LIMIT 1", ())
                else: raise AssertionError(op)
                seen.append({"op": op, "http": None, "code": None})
            st = sc.status(db); seen[-1]["revisionAfter"] = st.get("revision") if st["state"] == "ready" else None
    finally:
        editor.close()
    return seen


class OracleCases(unittest.TestCase):
    def test_generated_fixtures_are_current(self):
        self.assertEqual(gen.main.__module__, "generate_sidecar_2")
        for rel, body in gen.files().items(): self.assertEqual((S/rel).read_text(encoding="utf-8"), body, rel)

    def test_cases_match_the_oracle(self):
        self.maxDiff = None
        self.assertEqual([c["id"] for c in CASES["cases"]], list(ORACLE))
        for case in CASES["cases"]:
            with self.subTest(case["id"]), tempfile.TemporaryDirectory() as tmp:
                want = [{k: v for k, v in s.items() if k != "note"} for s in ORACLE[case["id"]]["steps"]]
                self.assertEqual(run_case(case, tmp), want)


class Storage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.db = Path(self.tmp.name)/"editor.sqlite3"; self.editor = Editor(self.db)
        _, st = self.editor.call(ROUTE["start"], {}); self.sid = st["sidecarId"]
        self.editor.call(ROUTE["import"], {"sidecarId": self.sid, "expectedRevision": 0, "idempotencyKey": "k1", "files": {r: b64(v) for r, v in raw_set("kepware").items()}})
    def tearDown(self): self.editor.close(); self.tmp.cleanup()

    def decide(self, n, rev, key):
        return self.editor.call(ROUTE["decision"], {"sidecarId": self.sid, "expectedRevision": rev, "idempotencyKey": key,
                                                    "snapshotDigest": digest_of("kepware"), "document": b64((S/f"decisions/d{n}.json").read_bytes())})

    def test_review_rows_are_immutable_outside_a_restore(self):
        self.decide(1, 1, "k2")
        self.editor.call(ROUTE["assessment"], {"sidecarId": self.sid, "expectedRevision": 2, "idempotencyKey": "k3",
                                                "snapshotDigest": digest_of("kepware"), "document": b64((S/"assessments/a1.json").read_bytes())})
        code, b = self.editor.call(ROUTE["backup"], {"sidecarId": self.sid, "expectedRevision": 3})
        self.assertEqual(self.editor.call(ROUTE["restore"], {"sidecarId": self.sid, "expectedRevision": 3, "backup": b["backup"]})[0], 200)
        with closing(sqlite3.connect(sc.path(self.db))) as c:
            for t in ("decisions", "assessments", "restores", "blobs", "sets", "requests"):
                self.assertGreater(c.execute(f"SELECT count(*) FROM {t}").fetchone()[0], 0, t)
                for statement in (f"UPDATE {t} SET seq=seq" if t not in ("blobs", "requests") else f"UPDATE {t} SET body=body" if t == "blobs" else f"UPDATE {t} SET reply=reply", f"DELETE FROM {t}"):
                    with self.subTest(statement), self.assertRaisesRegex(sqlite3.DatabaseError, "immutable"): c.execute(statement)
            self.assertEqual(c.execute("SELECT count(*) FROM restore_guard").fetchone()[0], 0)

    def test_restore_keeps_the_backup_and_the_replaced_content(self):
        self.decide(1, 1, "k2"); code, b = self.editor.call(ROUTE["backup"], {"sidecarId": self.sid, "expectedRevision": 2})
        before = (sc.backups(self.db)/b["backup"]).read_bytes(); self.decide(2, 2, "k3")
        code, r = self.editor.call(ROUTE["restore"], {"sidecarId": self.sid, "expectedRevision": 3, "backup": b["backup"]})
        self.assertEqual(code, 200); self.assertEqual((sc.backups(self.db)/b["backup"]).read_bytes(), before)
        with closing(sc._open(sc.backups(self.db)/r["saved"], "ro")) as c:
            self.assertEqual(len(sc._sets(c)[0]["decisions"]), 2)
        self.assertEqual([p.name for p in self.db.parent.iterdir() if p.name.endswith(".tmp")], [])

    def test_two_windows_deciding_on_the_same_revision(self):
        results = []
        threads = [threading.Thread(target=lambda k=k: results.append(self.decide(1, 1, k))) for k in ("k2", "k3")]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(sorted(code for code, _ in results), [200, 409])
        self.assertEqual(len(sc.status(self.db)["sets"][0]["decisions"]), 1)

    def test_migration_keeps_the_v1_file_as_a_backup(self):
        self.editor.close(); tmp = Path(self.tmp.name)/"m"; tmp.mkdir(); db = tmp/"editor.sqlite3"; self.editor = Editor(db)
        sc._create(self.editor.store, 1, [raw_set("kepware")]); v1 = sc.path(db).read_bytes()
        self.assertEqual(self.editor.call(ROUTE["migrate"], {})[0], 200)
        [name] = [p.name for p in sc.backups(db).iterdir()]
        with closing(sc._open(sc.backups(db)/name, "ro")) as c: self.assertEqual(sc._meta(c)["schemaVersion"], 1)
        self.assertTrue(name.startswith("v1-r1-")); self.assertNotEqual(sc.path(db).read_bytes(), v1)

    def test_restore_from_another_sidecar_is_invalid(self):
        code, b = self.editor.call(ROUTE["backup"], {"sidecarId": self.sid, "expectedRevision": 1})
        with closing(sqlite3.connect(sc.backups(self.db)/b["backup"])) as c: c.execute("UPDATE meta SET sidecar_id='other'"); c.commit()
        code, r = self.editor.call(ROUTE["restore"], {"sidecarId": self.sid, "expectedRevision": 1, "backup": b["backup"]})
        self.assertEqual((code, r["code"]), (422, "sidecar.backup-invalid"))

    def test_restore_from_a_backup_bound_elsewhere_is_invalid(self):
        code, b = self.editor.call(ROUTE["backup"], {"sidecarId": self.sid, "expectedRevision": 1})
        with closing(sqlite3.connect(sc.backups(self.db)/b["backup"])) as c: c.execute("UPDATE meta SET binding='0'"); c.commit()
        code, r = self.editor.call(ROUTE["restore"], {"sidecarId": self.sid, "expectedRevision": 1, "backup": b["backup"]})
        self.assertEqual((code, r["code"]), (422, "sidecar.backup-invalid"))


if __name__ == "__main__":
    unittest.main()
