"""P4-F B2a: final tag exploration over the interpretation sidecar (fixtures/solution-intake/explore-1/RULES.md).

The oracle (explore-1/oracle.json) was written from the rules, the cases and the fixture documents by a separate
author who did not read the implementation. Each case runs on a fresh workspace database with a real server.
"""
import hashlib, json, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc
from test_p4f_sidecar1 import Editor, FILES
from test_p4f_sidecar2 import b64, tamper

F = R/"fixtures/solution-intake"; E = F/"explore-1"; S2 = F/"sidecar-2"
CASES = json.loads((E/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((E/"oracle.json").read_text(encoding="utf-8"))["cases"]}
EXPLORE = "/api/interpretations-explore"
NEVER = {"payload", "namespace", "nativePath", "basis"}


def digest_of(name): return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]


def keys(value):
    if isinstance(value, dict): return set(value) | {k for v in value.values() for k in keys(v)}
    if isinstance(value, list): return {k for v in value for k in keys(v)}
    return set()


def setup(editor, db, steps):
    assert editor.call("/api/interpretations-start", {})[0] == 200
    for i, step in enumerate(steps):
        st = sc.status(db); body = {"sidecarId": st["sidecarId"], "expectedRevision": st["revision"], "idempotencyKey": f"k{i}"}
        if "import" in step:
            body["files"] = {r: b64((F/CASES["sets"][step["import"]]/f).read_bytes()) for r, f in FILES.items()}; route = "import"
        elif "decision" in step or "assessment" in step:
            route = "decision" if "decision" in step else "assessment"
            body.update(snapshotDigest=digest_of("kepware"), document=b64((S2/step[route]).read_bytes()))
        elif step["harness"] == "tamper-set":
            tamper(sc.path(db), "SELECT snapshot_sha256 FROM sets ORDER BY seq LIMIT 1", ()); continue
        else:
            d = sc.status(db)["sets"][0]["snapshot"]["digest"]
            tamper(sc.path(db), "SELECT document_sha256 FROM decisions WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (d,)); continue
        code, reply = editor.call(f"/api/interpretations-{route}", body)
        assert code == 200, (step, reply)


def run_case(case, tmp):
    db = Path(tmp)/"editor.sqlite3"; editor = Editor(db); seen = []
    try:
        setup(editor, db, case["setup"])
        before = hashlib.sha256(sc.path(db).read_bytes()).hexdigest()
        for req in case["requests"]:
            body = {("snapshotDigest" if k == "snapshot" else k): (digest_of(v) if k == "snapshot" else v) for k, v in req.items()}
            code, reply = editor.call(EXPLORE, body)
            seen.append({"http": code, "code": reply.get("code") if code != 200 else None, "body": reply if code == 200 else None})
        after = hashlib.sha256(sc.path(db).read_bytes()).hexdigest()
    finally:
        editor.close()
    return seen, before == after


class OracleCases(unittest.TestCase):
    def test_cases_match_the_oracle(self):
        self.assertEqual(sorted(ORACLE), sorted(c["id"] for c in CASES["cases"]))
        for case in CASES["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                seen, unchanged = run_case(case, tmp)
                expected = [{k: r[k] for k in ("http", "code", "body")} for r in ORACLE[case["id"]]["replies"]]
                self.assertEqual(seen, expected)
                self.assertTrue(unchanged, "exploring changed the sidecar file")

    def test_replies_never_carry_payloads_or_paths(self):
        for case in CASES["cases"]:
            with tempfile.TemporaryDirectory() as tmp:
                seen, _ = run_case(case, tmp)
                for r in seen:
                    if r["body"] is not None: self.assertFalse(keys(r["body"]) & NEVER, case["id"])


if __name__ == "__main__":
    unittest.main()
