"""P4-F B1a: the interpretation sidecar, schema version 1, through the editor HTTP API.

The oracle (fixtures/solution-intake/sidecar-1/oracle.json) was written from RULES.md and the fixture documents by a
separate author who did not read the implementation. Each case runs on a fresh workspace database with a real
server; the harness operations of cases.json act on the files directly.
"""
import base64, json, shutil, sqlite3, sys, tempfile, threading, unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server, interpretation_sidecar as sc

F = R/"fixtures/solution-intake"; S = F/"sidecar-1"
CASES = json.loads((S/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((S/"oracle.json").read_text(encoding="utf-8"))["cases"]}
FILES = {"snapshot": "interpretation-snapshot.json", "bundle": "source-bundle.json", "profile": "interpretation-profile.json"}


class Editor:
    def __init__(self, db):
        self.store = server.Store(db); self.http = server.make_server(self.store, 0)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
    def close(self): self.http.shutdown(); self.http.server_close()
    def call(self, path, body=None):
        req = Request(f"http://127.0.0.1:{self.http.server_port}{path}", data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "X-Tyr-Editor": "1"}, method="GET" if body is None else "PUT")
        try:
            with urlopen(req) as r: return r.status, json.load(r)
        except HTTPError as e:
            with e: return e.code, json.load(e)


def files_of(step):
    raw = {}
    for role, name in FILES.items():
        source = step.get("roles", {}).get(role)
        folder, own = (source.split(":") if source else (step["set"], role))
        raw[role] = (F/CASES["sets"][folder]/FILES[own]).read_bytes()
    m = step.get("mutate")
    if m and m["kind"] == "truncate": raw[m["role"]] = raw[m["role"]][:len(raw[m["role"]]) // 2]
    if m and m["kind"] == "append-spaces": raw[m["role"]] += b" " * m["count"]
    if m and m["kind"] == "replace-text":
        text = raw[m["role"]].decode("utf-8"); assert m["old"] in text; raw[m["role"]] = text.replace(m["old"], m["new"], 1).encode("utf-8")
    enc = {r: base64.b64encode(b).decode() for r, b in raw.items()}
    if m and m["kind"] == "bad-base64": enc[m["role"]] = "!!!"
    return enc


def shape_set(s):
    return {"snapshotDigest": s["snapshot"]["digest"], "bundleDigest": s["bundle"]["digest"], "profileDigest": s["profile"]["digest"],
            "sidecarRevision": s["sidecarRevision"], "workspaceRevision": s["workspaceRevision"], "integrity": s["integrity"]}


def observe(op, code, reply):
    out = {"op": op, "http": code, "code": reply.get("code") if code != 200 else None}
    if code == 200 and op in ("status", "start"):
        out["state"] = reply["state"]
        if reply["state"] == "ready": out.update(revision=reply["revision"], sets=[shape_set(s) for s in reply["sets"]])
        elif "schemaVersion" in reply: out["schemaVersion"] = reply["schemaVersion"]
    if code == 200 and op == "import": out.update(imported=reply["imported"], revision=reply["revision"], set=shape_set(reply["set"]))
    return out


def run_case(case, tmp):
    db = Path(tmp)/"a"/"editor.sqlite3"; editor = Editor(db); seen = []
    try:
        for step in case["steps"]:
            op = step["op"]; p = sc.path(db)
            if op == "status": seen.append(observe(op, *editor.call("/api/interpretations")))
            elif op == "start": seen.append(observe(op, *editor.call("/api/interpretations-start", {})))
            elif op == "import":
                st = sc.status(db)
                body = {"sidecarId": step.get("sidecarId", st.get("sidecarId", "none")), "expectedRevision": step["expectedRevision"],
                        "idempotencyKey": step["key"], "files": files_of(step)}
                seen.append(observe(op, *editor.call("/api/interpretations-import", body)))
            else:
                if op == "write-garbage": p.write_bytes(b"not a sqlite database".ljust(64, b"."))
                elif op == "set-schema-version":
                    with closing(sqlite3.connect(p)) as c: c.execute("UPDATE meta SET schema_version=?", (step["value"],)); c.commit()
                elif op == "move-pair":
                    editor.close(); new = Path(tmp)/"b"/"editor.sqlite3"; new.parent.mkdir()
                    shutil.copy2(db, new); shutil.copy2(p, sc.path(new)); db = new; editor = Editor(db)
                elif op == "tamper-stored":
                    column = {"snapshot": "snapshot_sha256", "bundle": "bundle_sha256", "profile": "profile_sha256"}[step["role"]]
                    with closing(sqlite3.connect(p)) as c:
                        h = c.execute(f"SELECT {column} FROM sets ORDER BY seq LIMIT 1 OFFSET ?", (step["set"],)).fetchone()[0]
                        body = bytearray(c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()[0]); body[-2] ^= 1
                        c.execute("DROP TRIGGER blobs_immutable_update"); c.execute("UPDATE blobs SET body=? WHERE sha256=?", (bytes(body), h)); c.commit()
                else: raise AssertionError(op)
                seen.append({"op": op, "http": None, "code": None})
            st = sc.status(db); seen[-1]["fileExists"] = sc.path(db).exists()
            seen[-1]["revisionAfter"] = st.get("revision") if st["state"] == "ready" else None
    finally:
        editor.close()
    return seen


class OracleCases(unittest.TestCase):
    def test_cases_match_the_oracle(self):
        self.assertEqual([c["id"] for c in CASES["cases"]], list(ORACLE))
        for case in CASES["cases"]:
            with self.subTest(case["id"]), tempfile.TemporaryDirectory() as tmp:
                want = [{k: v for k, v in s.items() if k != "note"} for s in ORACLE[case["id"]]["steps"]]
                self.assertEqual(run_case(case, tmp), want)


def sets_raw(name):
    return {r: base64.b64encode((F/CASES["sets"][name]/f).read_bytes()).decode() for r, f in FILES.items()}


class Isolation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.db = Path(self.tmp.name)/"editor.sqlite3"; self.editor = Editor(self.db)
    def tearDown(self): self.editor.close(); self.tmp.cleanup()

    def main_db(self):
        with closing(sqlite3.connect(self.db)) as c:
            return (c.execute("SELECT type, name, sql FROM sqlite_master ORDER BY name").fetchall(),
                    c.execute("SELECT revision, body, updated_at FROM workspace").fetchall(),
                    c.execute("SELECT * FROM preview_scenarios").fetchall())

    def test_path_rule(self):
        self.assertEqual(sc.path(Path("x")/"editor.sqlite3"), Path("x")/"editor.interpretations.sqlite3")

    def test_editor_without_the_feature_never_touches_the_sidecar(self):
        for path in ("/api/workspace", "/api/scenarios", "/api/submissions", "/api/interpretations"): self.editor.call(path)
        code, _ = self.editor.call("/api/workspace", {"revision": 0, "workspace": server.EMPTY}); self.assertEqual(code, 200)
        self.editor.close(); self.editor = Editor(self.db)
        self.assertEqual(sorted(p.name for p in self.db.parent.iterdir()), ["editor.sqlite3"])

    def test_sidecar_writes_leave_the_workspace_database_unchanged(self):
        before = self.main_db()
        code, st = self.editor.call("/api/interpretations-start", {}); self.assertEqual(code, 200)
        code, _ = self.editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": "k1", "files": sets_raw("kepware")})
        self.assertEqual(code, 200)
        self.assertEqual(self.main_db(), before)
        self.assertEqual(sorted(p.name for p in self.db.parent.iterdir()), ["editor.interpretations.sqlite3", "editor.sqlite3"])

    def test_two_windows_importing_on_the_same_revision(self):
        _, st = self.editor.call("/api/interpretations-start", {}); results = []
        def go(key, name):
            results.append(self.editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": key, "files": sets_raw(name)}))
        threads = [threading.Thread(target=go, args=a) for a in (("k1", "kepware"), ("k2", "pio"))]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(sorted(code for code, _ in results), [200, 409])
        self.assertEqual([r.get("code") for code, r in results if code == 409], ["sidecar.stale"])
        self.assertEqual(sc.status(self.db)["revision"], 1)

    def test_stored_rows_are_immutable(self):
        _, st = self.editor.call("/api/interpretations-start", {})
        self.editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": "k1", "files": sets_raw("kepware")})
        with closing(sqlite3.connect(sc.path(self.db))) as c:
            for statement in ("UPDATE blobs SET body=x'00'", "DELETE FROM blobs", "UPDATE sets SET pins='{}'", "DELETE FROM sets",
                              "UPDATE requests SET reply='{}'", "DELETE FROM requests"):
                with self.subTest(statement), self.assertRaisesRegex(sqlite3.DatabaseError, "immutable"): c.execute(statement)

    def test_status_of_a_damaged_file_does_not_change_it(self):
        p = sc.path(self.db); p.write_bytes(b"x" * 64)
        self.assertEqual(self.editor.call("/api/interpretations"), (200, {"state": "damaged"}))
        self.assertEqual(self.editor.call("/api/interpretations-start", {})[0], 409)
        self.assertEqual(p.read_bytes(), b"x" * 64)

    def test_a_sqlite_file_not_marked_as_a_sidecar_is_damaged(self):
        self.editor.call("/api/interpretations-start", {})
        with closing(sqlite3.connect(sc.path(self.db))) as c: c.execute("PRAGMA application_id=0"); c.commit()
        self.assertEqual(self.editor.call("/api/interpretations"), (200, {"state": "damaged"}))

    def test_stored_bytes_changed_without_changing_the_document_are_damaged(self):
        _, st = self.editor.call("/api/interpretations-start", {})
        self.editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": "k1", "files": sets_raw("kepware")})
        with closing(sqlite3.connect(sc.path(self.db))) as c:
            h, = c.execute("SELECT snapshot_sha256 FROM sets").fetchone(); body = bytes(c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()[0])
            c.execute("DROP TRIGGER blobs_immutable_update"); c.execute("UPDATE blobs SET body=? WHERE sha256=?", (body + b" ", h)); c.commit()
        self.assertEqual([s["integrity"] for s in sc.status(self.db)["sets"]], ["damaged"])

    def test_start_request_must_be_empty(self):
        code, reply = self.editor.call("/api/interpretations-start", {"x": 1})
        self.assertEqual((code, reply["code"]), (422, "sidecar.request")); self.assertFalse(sc.path(self.db).exists())


if __name__ == "__main__":
    unittest.main()
