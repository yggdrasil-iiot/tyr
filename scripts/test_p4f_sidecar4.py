"""P4-F C4b-1: the interpretation sidecar, schema version 4 (editor and wire documents, migration, backup names).
The oracle (fixtures/solution-intake/sidecar-4/oracle.json) was written from the rules, the cases and the fixture
documents by a separate author who did not read the implementation. Each case runs on a fresh workspace database with a
real server; the harness operations of cases.json act on the files directly. Fixtures are synthetic."""
import base64, json, sqlite3, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc, generate_sidecar_4 as gen
from test_p4f_sidecar1 import Editor, FILES
from test_p4f_sidecar2 import tamper
F = R/"fixtures/solution-intake"; S = F/"sidecar-4"
CASES = json.loads((S/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((S/"oracle.json").read_text(encoding="utf-8"))["cases"]}
ROUTE = {"start": "/api/interpretations-start", "import": "/api/interpretations-import", "decision": "/api/interpretations-decision",
         "editor": "/api/interpretations-editor", "backup": "/api/interpretations-backup", "restore": "/api/interpretations-restore",
         "migrate": "/api/interpretations-migrate"}


def b64(raw): return base64.b64encode(raw).decode()
def raw_set(name): return {r: (F/CASES["sets"][name]/f).read_bytes() for r, f in FILES.items()}
def snapshot_digest(name): return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]
def raw(ref):
    if ref.startswith("raw:"): return ref[4:].encode("utf-8")
    return ((S if ref.startswith("variants/") else F)/ref).read_bytes()
def wire_refs(w): return CASES["wire"][w] if isinstance(w, str) else w


def observe(op, code, reply):
    out = {"op": op, "http": code, "code": reply.get("code") if code != 200 else None}
    if code != 200: return out
    if op in ("status", "start", "migrate"):
        out["state"] = reply["state"]
        if reply["state"] == "ready":
            out.update(schemaVersion=reply["schemaVersion"], revision=reply["revision"], sets=len(reply["sets"]), backupsCount=len(reply["backups"]),
                       editor=[{"kind": e["document"]["kind"], "id": e["document"]["id"], "integrity": e["integrity"], "check": e["check"]} for e in reply["editor"]],
                       wire={"count": len(reply["wire"]), "damaged": sum(w["integrity"] != "ok" for w in reply["wire"])})
        elif "schemaVersion" in reply: out["schemaVersion"] = reply["schemaVersion"]
    elif op == "editor": out.update(stored=reply["stored"], revision=reply["revision"], documentId=reply["document"]["id"], wireStored=len(reply.get("wire", [])))
    elif op in ("import", "decisions", "backup", "restore"): out["revision"] = reply["revision"]
    return out


def flip(p, table, column, order, index):
    with closing(sqlite3.connect(p)) as c: h, = c.execute(f"SELECT {column} FROM {table} ORDER BY {order} LIMIT 1 OFFSET ?", (index,)).fetchone()
    tamper(p, "SELECT ?", (h,))


def run_case(case, tmp):
    db = Path(tmp)/"a"/"editor.sqlite3"; editor = Editor(db); seen = []; names = {}
    try:
        for i, step in enumerate(case["steps"]):
            op = step["op"]; p = sc.path(db); st = sc.status(db); sid = step.get("sidecarId", st.get("sidecarId", "none"))
            if op == "status": seen.append(observe(op, *editor.call("/api/interpretations")))
            elif op in ("start", "migrate"): seen.append(observe(op, *editor.call(ROUTE[op], {})))
            elif op == "decisions":
                rev = step["expectedRevision"]; code, reply = None, None
                for n, d in enumerate(json.loads((F/CASES["decisions"][step["set"]]).read_text(encoding="utf-8"))):
                    code, reply = editor.call(ROUTE["decision"], {"sidecarId": sid, "expectedRevision": rev, "idempotencyKey": f"d{n}",
                                                                  "snapshotDigest": snapshot_digest(step["set"]), "document": b64(json.dumps(d, ensure_ascii=False).encode("utf-8"))})
                    if code != 200: break
                    rev = reply["revision"]
                seen.append(observe(op, code, reply))
            elif op in ROUTE:
                body = {"sidecarId": sid, "expectedRevision": step["expectedRevision"]}
                if op == "import": body.update(idempotencyKey=step["key"], files={r: b64(v) for r, v in raw_set(step["set"]).items()})
                if op == "editor":
                    body.update(idempotencyKey=step["key"], document=b64(raw(step["document"])), wire=[b64(raw(w)) for w in wire_refs(step["wire"])])
                    if step.get("wireNotList"): body["wire"] = "not a list"
                    if step.get("wireObject"): body["wire"] = {}
                if op == "restore":
                    ref = step["backup"]
                    body["backup"] = names[ref["fromStep"]] if "fromStep" in ref else next(x.name for x in sc.backups(db).iterdir() if x.name.startswith(ref["prefix"]))
                code, reply = editor.call(ROUTE[op], body)
                if op == "backup" and code == 200: names[i] = reply["backup"]
                seen.append(observe(op, code, reply))
            else:
                if op == "create-v3": sc._create(editor.store, 3, [raw_set("g211")])
                elif op == "create-v1": sc._create(editor.store, 1, [raw_set("g211")])
                elif op == "set-schema-version":
                    with closing(sqlite3.connect(p)) as c: c.execute("UPDATE meta SET schema_version=?", (step["value"],)); c.commit()
                elif op == "tamper-set": flip(p, "sets", "snapshot_sha256", "seq", step["set"])
                elif op == "tamper-wire": flip(p, "wire_documents", "sha256", "kind, id, version", step["index"])
                elif op == "tamper-editor": flip(p, "editor_documents", "document_sha256", "seq", step["index"])
                else: raise AssertionError(op)
                seen.append({"op": op, "http": None, "code": None})
            st = sc.status(db); seen[-1]["revisionAfter"] = st.get("revision") if st["state"] == "ready" else None
    finally:
        editor.close()
    return seen


class OracleCases(unittest.TestCase):
    def test_generated_fixtures_are_current(self):
        for rel, body in gen.files().items(): self.assertEqual((S/rel).read_text(encoding="utf-8"), body, rel)

    def test_cases_match_the_oracle(self):
        self.maxDiff = None
        self.assertEqual([c["id"] for c in CASES["cases"]], list(ORACLE))
        for case in CASES["cases"]:
            with self.subTest(case["id"]), tempfile.TemporaryDirectory() as tmp:
                want = [{k: v for k, v in s.items() if k != "note"} for s in ORACLE[case["id"]]["steps"]]
                self.assertEqual(run_case(case, tmp), want)


class Storage(unittest.TestCase):
    def chain(self, tmp):
        case = next(c for c in CASES["cases"] if c["id"] == "store-chain")
        run_case(dict(case, steps=case["steps"][:-1]), tmp)
        return Path(tmp)/"a"/"editor.sqlite3"

    def test_new_rows_are_immutable_outside_a_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self.chain(tmp)
            with closing(sqlite3.connect(sc.path(db))) as c:
                for t in ("wire_documents", "editor_documents"):
                    self.assertGreater(c.execute(f"SELECT count(*) FROM {t}").fetchone()[0], 0, t)
                    for statement in (f"UPDATE {t} SET seq=seq", f"DELETE FROM {t}"):
                        with self.subTest(statement), self.assertRaisesRegex(sqlite3.DatabaseError, "immutable"): c.execute(statement)

    def test_the_workspace_database_is_never_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"a"/"editor.sqlite3"; editor = Editor(db)
            try: before = db.read_bytes()
            finally: editor.close()
            case = next(c for c in CASES["cases"] if c["id"] == "store-chain")
            run_case(case, tmp)
            self.assertEqual(db.read_bytes(), before)

    def test_migration_keeps_every_earlier_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"editor.sqlite3"; editor = Editor(db)
            try:
                sc._create(editor.store, 3, [raw_set("g211")])
                with closing(sqlite3.connect(sc.path(db))) as c: before = {t: c.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in sc.CONTENT[:7]}
                self.assertEqual(editor.call(ROUTE["migrate"], {})[0], 200)
                with closing(sqlite3.connect(sc.path(db))) as c:
                    self.assertEqual({t: c.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in sc.CONTENT[:7]}, before)
                    self.assertEqual(c.execute("SELECT schema_version FROM meta").fetchone()[0], 4)
            finally: editor.close()

    def test_every_schema_version_has_one_backup_name_rule(self):
        for name in ("r3-0123456789ab.sqlite3", "v1-r0-0123456789ab.sqlite3", "v3-r12-0123456789ab.sqlite3", "v10-r1-0123456789ab.sqlite3"):
            with self.subTest(name): self.assertTrue(sc.BACKUP.fullmatch(name))
        for name in ("v0-r1-0123456789ab.sqlite3", "v-r1-0123456789ab.sqlite3", "r1-0123456789AB.sqlite3", "../r1-0123456789ab.sqlite3"):
            with self.subTest(name): self.assertFalse(sc.BACKUP.fullmatch(name))

    def test_each_stored_document_records_its_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self.chain(tmp)
            digest = json.loads((F/CASES["sets"]["g211"]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]
            self.assertEqual([e["snapshotDigest"] for e in sc.status(db)["editor"]], [None, digest, digest])

    def test_a_later_decision_changes_no_stored_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self.chain(tmp)
            with closing(sqlite3.connect(sc.path(db))) as c: rows = c.execute("SELECT * FROM editor_documents ORDER BY seq").fetchall()
            self.assertEqual([e["check"] for e in sc.status(db)["editor"]], ["ok", "ok", "ok"])
            with closing(sqlite3.connect(sc.path(db))) as c: self.assertEqual(c.execute("SELECT * FROM editor_documents ORDER BY seq").fetchall(), rows)


if __name__ == "__main__": unittest.main()
