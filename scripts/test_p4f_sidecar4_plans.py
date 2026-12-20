"""P4-F C4b-2: conversion plans in the interpretation sidecar (computed from stored documents, checked again on read,
interrupted writes and retries). The oracle (fixtures/solution-intake/sidecar-4-plans/oracle.json) was written from the
rules, the cases and the fixture documents by a separate author who did not read the implementation. Each case runs
on a fresh workspace database with a real server; an interrupted write is run in this process with the sidecar's
interruption seam. The common first steps (CHAIN of the generator) are run once and their files copied for the next
case, at the same path (the sidecar is bound to the workspace path). Fixtures are synthetic."""
import atexit, base64, json, shutil, sqlite3, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc, interpretation_conversion_plans_216 as cp, generate_sidecar_4_plans as gen
import test_p4f_sidecar4 as t4
from test_p4f_sidecar1 import Editor
F = R/"fixtures/solution-intake"; S = F/"sidecar-4-plans"
CASES = json.loads((S/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((S/"oracle.json").read_text(encoding="utf-8"))["cases"]}
PIN = ("kind", "contractVersion", "id", "version", "digest")
ROOT = Path(tempfile.mkdtemp(prefix="tyr-plans-")); atexit.register(shutil.rmtree, ROOT, True)
CACHE = {}


class Interrupted(Exception): pass


def raw(ref): return ((S if ref.startswith("variants/") else F)/ref).read_bytes() if not ref.startswith("raw:") else ref[4:].encode("utf-8")
def b64(b): return base64.b64encode(b).decode()
def pin(ref): d = json.loads(raw(ref).decode("utf-8")); return {k: d[k] for k in PIN}


def plan_body(step, sid):
    subject = pin(step["subject"]); subject.update(step.get("subjectSet", {}))
    if "subjectDrop" in step: subject.pop(step["subjectDrop"])
    body = {"sidecarId": step.get("sidecarId", sid), "expectedRevision": step["expectedRevision"], "idempotencyKey": step["key"],
            "planId": step["planId"], "subject": subject, "run": step["runRaw"] if "runRaw" in step else (pin(step["run"]) if step["run"] else None)}
    if step.get("extraKey"): body["note"] = "x"
    return body


def observe(code, reply):
    out = {"op": "plan", "http": code, "code": reply.get("code") if code != 200 else None}
    if code == 200: out.update(stored=reply["stored"], revision=reply["revision"], documentId=reply["document"]["id"], status=reply["status"], blockers=reply["blockers"])
    return out


def interrupted(store, body, at):
    def fault(point):
        if point == at: raise Interrupted(point)
    sc._fault = fault
    try: sc.plan(store, body)
    except Interrupted: return {"op": "plan", "http": None, "code": "interrupted"}
    finally: sc._fault = lambda point: None
    raise AssertionError("the write was not interrupted at " + at)


def _steps(steps, start, seen, extra=None):
    """Run steps[start:] on the files under ROOT/a. Plan, decision, backup and restore steps here; every other step
    through the sidecar-4 harness, one step at a time on the same files. `extra(editor, step, sid)` may observe a step
    kind of another test module (it returns the observation, or None for a step it does not know)."""
    db = ROOT/"a"/"editor.sqlite3"; editor = Editor(db); names = {}
    try:
        for i in range(start, len(steps)):
            step = steps[i]; st = sc.status(db); sid = st.get("sidecarId", "none")
            seen_extra = extra(editor, step, sid) if extra else None
            if seen_extra is not None: seen.append(seen_extra)
            elif step["op"] == "plan":
                body = plan_body(step, sid)
                seen.append(interrupted(editor.store, body, step["interrupt"]) if "interrupt" in step else observe(*editor.call("/api/interpretations-plan", body)))
            elif step["op"] == "decision":
                digest = t4.snapshot_digest(next(s["set"] for s in steps if s["op"] == "import"))
                code, reply = editor.call(t4.ROUTE["decision"], {"sidecarId": sid, "expectedRevision": step["expectedRevision"], "idempotencyKey": step["key"],
                                                                 "snapshotDigest": digest, "document": b64(raw(step["document"]))})
                seen.append({"op": "decision", "http": code, "code": reply.get("code") if code != 200 else None, **({"revision": reply["revision"]} if code == 200 else {})})
            elif step["op"] == "backup":
                code, reply = editor.call(t4.ROUTE["backup"], {"sidecarId": sid, "expectedRevision": step["expectedRevision"]})
                if code == 200: names[i] = reply["backup"]
                seen.append(t4.observe("backup", code, reply))
            elif step["op"] == "restore":
                code, reply = editor.call(t4.ROUTE["restore"], {"sidecarId": sid, "expectedRevision": step["expectedRevision"], "backup": names[step["backup"]["fromStep"]]})
                seen.append(t4.observe("restore", code, reply))
            else:
                editor.close(); seen.extend(t4.run_case({"steps": [step]}, ROOT)); editor = Editor(db)
                continue
            st = sc.status(db); seen[-1]["revisionAfter"] = st.get("revision") if st["state"] == "ready" else None
    finally:
        editor.close()
    return seen


def run_case(case, extra=None):
    shutil.rmtree(ROOT/"a", ignore_errors=True)
    steps = case["steps"]; n = len(gen.CHAIN)
    if steps[:n] != gen.CHAIN: return _steps(steps, 0, [], extra)
    if "chain" not in CACHE:
        seen = _steps(gen.CHAIN, 0, [])
        CACHE["chain"] = (seen, {p.name: p.read_bytes() for p in (ROOT/"a").iterdir() if p.is_file()})
        shutil.rmtree(ROOT/"a")
    seen, files = CACHE["chain"]
    (ROOT/"a").mkdir()
    for name, body in files.items(): (ROOT/"a"/name).write_bytes(body)
    return _steps(steps, n, [dict(s) for s in seen], extra)


class OracleCases(unittest.TestCase):
    def test_generated_fixtures_are_current(self):
        for rel, body in gen.files().items(): self.assertEqual((S/rel).read_text(encoding="utf-8"), body, rel)

    def test_cases_match_the_oracle(self):
        self.maxDiff = None
        self.assertEqual([c["id"] for c in CASES["cases"]], list(ORACLE))
        for case in CASES["cases"]:
            with self.subTest(case["id"]):
                want = [{k: v for k, v in s.items() if k != "note"} for s in ORACLE[case["id"]]["steps"]]
                self.assertEqual(run_case(case), want)


def case(cid): return next(c for c in CASES["cases"] if c["id"] == cid)


class Storage(unittest.TestCase):
    def test_a_stored_plan_is_the_plan_of_the_merged_fixture(self):
        """The plan the sidecar computes for recipe-a and its run is the merged C4a plan for the same documents."""
        run_case(dict(case("plan-candidate"), steps=case("plan-candidate")["steps"][:-1]))
        with closing(sqlite3.connect(sc.path(ROOT/"a"/"editor.sqlite3"))) as c:
            h, = c.execute("SELECT document_sha256 FROM editor_documents WHERE kind=?", (cp.KIND,)).fetchone()
            stored = json.loads(c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()[0])
        merged = json.loads((F/"conversion-plan-2.16.0/valid/g211-recipe-a-run.json").read_text(encoding="utf-8"))
        self.assertEqual(stored["body"], merged["body"])

    def test_the_workspace_database_is_never_written(self):
        shutil.rmtree(ROOT/"a", ignore_errors=True); db = ROOT/"a"/"editor.sqlite3"; editor = Editor(db)
        try: before = db.read_bytes()
        finally: editor.close()
        _steps(gen.CHAIN + [gen.PA, dict(gen.PA, key="p2", expectedRevision=gen.R1 + 1), {"op": "status"}], 0, [])
        self.assertEqual(db.read_bytes(), before)

    def test_a_stale_plan_keeps_its_bytes(self):
        steps = case("stale-decision")["steps"]
        run_case(dict(case("stale-decision"), steps=steps[:-2]))
        p = sc.path(ROOT/"a"/"editor.sqlite3")
        with closing(sqlite3.connect(p)) as c: rows = c.execute("SELECT * FROM editor_documents ORDER BY seq").fetchall()
        _steps(steps, len(steps) - 2, [])
        self.assertEqual([e["check"] for e in sc.status(ROOT/"a"/"editor.sqlite3")["editor"] if e["document"]["kind"] == cp.KIND], ["plan.stale", "ok"])
        with closing(sqlite3.connect(p)) as c: self.assertEqual(c.execute("SELECT * FROM editor_documents ORDER BY seq").fetchall(), rows)

    def test_a_plan_records_the_snapshot_of_its_subject(self):
        run_case(dict(case("plan-candidate"), steps=case("plan-candidate")["steps"][:-1]))
        editor = sc.status(ROOT/"a"/"editor.sqlite3")["editor"]
        self.assertEqual([e["document"]["kind"] for e in editor], ["semantic-context", "generation-contract", "virtual-run", cp.KIND])
        self.assertEqual(editor[3]["snapshotDigest"], editor[1]["snapshotDigest"]); self.assertIsNotNone(editor[3]["snapshotDigest"])

    def test_the_context_chain_reaches_the_subject_check(self):
        """The subject's own check gets the context's earlier contexts (none of the merged contracts has one)."""
        seen = []
        def checker(*args): seen.append(args[7]); return {"blockers": []}
        old = dict(cp.CHECKERS); cp.CHECKERS["2.11.0"] = checker
        try: cp.subject_result({"kind": "generation-contract", "contractVersion": "2.11.0"},
                               {"inputs": {k: None for k in ("snapshot", "bundle", "profile", "decisions", "context")} | {"chain": ["earlier"]}, "wire": {}})
        finally: cp.CHECKERS.clear(); cp.CHECKERS.update(old)
        self.assertEqual(seen, [("earlier",)])


if __name__ == "__main__": unittest.main()
