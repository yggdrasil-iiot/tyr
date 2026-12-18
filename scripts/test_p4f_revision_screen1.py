"""P4-F B4b: the revision read behind the comparison screen (fixtures/solution-intake/revision-screen-1/RULES.md).

The oracle (revision-screen-1/oracle.json) was written from the rules and the fixture documents by a separate author who
did not read the implementation. Each case runs on a fresh workspace database with a real server and a frozen clock.
"""
import hashlib, json, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc
from test_p4f_sidecar1 import Editor, FILES
from test_p4f_sidecar2 import b64, tamper
from test_p4f_transfer1 import mask, agree

F = R/"fixtures/solution-intake"; T = F/"revision-screen-1"; REV = F/"revision-1.1.0"; ED = F/"editor-2.0.0/valid"
CASES = json.loads((T/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((T/"oracle.json").read_text(encoding="utf-8"))["cases"]}
FROZEN = "2026-12-18T09:00:00Z"
ROUTE = "/api/interpretations-revision"


def digest_of(name):
    if name == "unknown": return "0" * 64
    return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]


def raw_set(name): return {r: (F/CASES["sets"][name]/f).read_bytes() for r, f in FILES.items()}


def run_case(case, tmp, hashes=None):
    db = Path(tmp)/"editor.sqlite3"; editor = Editor(db); seen = []; frozen, sc.now = sc.now, lambda: FROZEN
    try:
        if not case.get("noStart"): assert editor.call("/api/interpretations-start", {})[0] == 200
        for i, step in enumerate(case["steps"]):
            if step.get("harness") == "tamper-set":
                tamper(sc.path(db), "SELECT snapshot_sha256 FROM sets WHERE snapshot_digest=?", (digest_of(step["set"]),)); continue
            if step.get("harness") == "tamper-decision":
                tamper(sc.path(db), "SELECT document_sha256 FROM decisions WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (digest_of("s1"),)); continue
            out = {"step": i}
            if "revision" in step or "raw" in step:
                body = step["raw"] if "raw" in step else {"fromDigest": digest_of(step["revision"]["from"]), "toDigest": digest_of(step["revision"]["to"])}
                p = sc.path(db); before = p.read_bytes() if p.exists() else None
                code, reply = editor.call(ROUTE, body)
                if hashes is not None: hashes.append(before == (p.read_bytes() if p.exists() else None))
                out.update(http=code, code=reply.get("code") if code != 200 else None)
                if code == 200 and "revision" in step: out["reply"] = mask(reply)
                seen.append(out); continue
            st = sc.status(db); keyed = lambda key: {"sidecarId": st["sidecarId"], "expectedRevision": st["revision"], "idempotencyKey": key}
            if "import" in step:
                code, reply = editor.call("/api/interpretations-import", dict(keyed(f"i{i}"), files={r: b64(v) for r, v in raw_set(step["import"]).items()}))
            elif "decision" in step:
                code, reply = editor.call("/api/interpretations-decision", dict(keyed(f"d{i}"), snapshotDigest=digest_of("s1"), document=b64((ED/f"decision-{step['decision']}.json").read_bytes())))
            else:
                t = step["transfer"]; declaration = json.loads((REV/t["input"]).read_text(encoding="utf-8")); declaration.pop("workspace")
                code, reply = editor.call("/api/interpretations-transfer", dict(keyed(f"t{i}"), fromDigest=digest_of(t["from"]), toDigest=digest_of(t["to"]), declaration=declaration))
            out.update(http=code, code=reply.get("code") if code != 200 else None)
            seen.append(out)
    finally:
        sc.now = frozen; editor.close()
    return seen


class OracleCases(unittest.TestCase):
    def test_cases_match_the_oracle(self):
        self.assertEqual(sorted(ORACLE), sorted(c["id"] for c in CASES["cases"]))
        for case in CASES["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                want = [{k: v for k, v in r.items() if k != "note"} for r in ORACLE[case["id"]]["replies"]]
                got = run_case(case, tmp)
                self.assertEqual(len(got), len(want))
                for g, w in zip(got, want): self.assertTrue(agree(g, w), f"{json.dumps(g)[:600]}\n!=\n{json.dumps(w)[:600]}")


class Keys(unittest.TestCase):
    """What the fixtures cannot show: every fixture node shares one namespace and no only-on-one-side key has two nodes."""
    def test_namespace_is_part_of_the_key(self):
        snap = {"body": {"nativeNodes": [{"nodeId": "n.a", "kind": "tag", "namespace": "ns-1", "nativeId": "X"},
                                         {"nodeId": "n.b", "kind": "tag", "namespace": "ns-2", "nativeId": "X"}]}}
        self.assertEqual(sorted(sc._key_groups(snap)), [("ns-1", "X"), ("ns-2", "X")])

    def test_nodes_of_a_key_sorted(self):
        snap = {"body": {"nativeNodes": [{"nodeId": i, "kind": "tag", "namespace": "ns", "nativeId": "X"} for i in ("n.b", "n.c", "n.a")]}}
        self.assertEqual([n["nodeId"] for n in sc._key_groups(snap)[("ns", "X")]], ["n.a", "n.b", "n.c"])

    def test_extra_string_key_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"editor.sqlite3"; editor = Editor(db)
            try:
                editor.call("/api/interpretations-start", {})
                code, reply = editor.call(ROUTE, {"fromDigest": digest_of("s1"), "toDigest": digest_of("rename"), "note": "x"})
            finally: editor.close()
            self.assertEqual((code, reply.get("code")), (422, "sidecar.request"))


class ReadOnly(unittest.TestCase):
    def test_reads_change_no_byte(self):
        for case in CASES["cases"]:
            hashes = []
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                run_case(case, tmp, hashes)
                self.assertTrue(hashes and all(hashes))

    def test_screen_uses_the_route(self):
        js = (R/"frontend/interpretations.js").read_text(encoding="utf-8")
        for needle in ("'/api/interpretations-revision'", "'/api/interpretations-transfer'", "data-it-entry", "declared-by-reviewer"):
            self.assertIn(needle, js)
        self.assertNotIn("candidates", js)


if __name__ == "__main__":
    unittest.main()
