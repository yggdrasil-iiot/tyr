"""P4-F B2b: judging on the screen and the single review report (fixtures/solution-intake/review-1/RULES.md).

The oracle (review-1/oracle.json) was written from the rules, the cases and the fixture documents by a separate author
who did not read the implementation. Each case runs on a fresh workspace database with a real server and a frozen clock.
"""
import hashlib, json, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc
from test_p4f_sidecar1 import Editor, FILES
from test_p4f_sidecar2 import b64, tamper

F = R/"fixtures/solution-intake"; V = F/"review-1"; S2 = F/"sidecar-2"
CASES = json.loads((V/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((V/"oracle.json").read_text(encoding="utf-8"))["cases"]}
FROZEN = "2026-12-18T09:00:00Z"


def digest_of(name): return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]


def positions(db):
    st = sc.status(db)
    return {d["digest"]: f"#{i + 1}" for s in st.get("sets", []) for i, d in enumerate(s["decisions"])}


def mask(reply, marks):
    reply = json.loads(json.dumps(reply))
    if "document" in reply and reply["document"].get("kind") == "review-decision": reply["document"]["digest"] = marks[reply["document"]["digest"]]
    for d in reply.get("decisions", []): d["digest"] = marks[d["digest"]]
    return reply


def run_case(case, tmp):
    db = Path(tmp)/"editor.sqlite3"; editor = Editor(db); seen = []; frozen, sc.now = sc.now, lambda: FROZEN
    try:
        assert editor.call("/api/interpretations-start", {})[0] == 200
        for i, step in enumerate(case["steps"]):
            st = sc.status(db)
            if "harness" in step:
                d = st["sets"][0]["snapshot"]["digest"]
                tamper(sc.path(db), "SELECT document_sha256 FROM decisions WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (d,)); continue
            keyed = {"sidecarId": st["sidecarId"], "expectedRevision": step.get("expectedRevision", st["revision"]), "idempotencyKey": step.get("key", f"j{i}")}
            if "import" in step:
                code, reply = editor.call("/api/interpretations-import", dict(keyed, files={r: b64((F/CASES["sets"][step["import"]]/f).read_bytes()) for r, f in FILES.items()}))
                seen.append({"step": i, "http": code, "code": reply.get("code") if code != 200 else None, "body": None}); continue
            if "decision" in step or "assessment" in step:
                kind = "decision" if "decision" in step else "assessment"
                code, reply = editor.call(f"/api/interpretations-{kind}", dict(keyed, snapshotDigest=digest_of("kepware"), document=b64((S2/step[kind]).read_bytes())))
                seen.append({"step": i, "http": code, "code": reply.get("code") if code != 200 else None, "body": None}); continue
            if "judge" in step:
                code, reply = editor.call("/api/interpretations-judge", dict(keyed, snapshotDigest=digest_of(step.get("snapshot", "kepware")), **step["judge"]))
            else:
                r = step["report"]
                code, reply = editor.call("/api/interpretations-report", r["raw"] if "raw" in r else {"snapshotDigest": digest_of(r.get("snapshot", "kepware"))})
            seen.append({"step": i, "http": code, "code": reply.get("code") if code != 200 else None,
                         "body": mask(reply, positions(db)) if code == 200 else None})
    finally:
        sc.now = frozen; editor.close()
    return seen


class OracleCases(unittest.TestCase):
    def test_cases_match_the_oracle(self):
        self.assertEqual(sorted(ORACLE), sorted(c["id"] for c in CASES["cases"]))
        for case in CASES["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                expected = [{k: r[k] for k in ("step", "http", "code", "body")} for r in ORACLE[case["id"]]["replies"]]
                self.assertEqual(run_case(case, tmp), expected)


class Behaviour(unittest.TestCase):
    def test_report_reads_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"editor.sqlite3"; editor = Editor(db)
            try:
                editor.call("/api/interpretations-start", {}); st = sc.status(db)
                editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": "i",
                                                            "files": {r: b64((F/CASES["sets"]["kepware"]/f).read_bytes()) for r, f in FILES.items()}})
                before = hashlib.sha256(sc.path(db).read_bytes()).hexdigest()
                code, _ = editor.call("/api/interpretations-report", {"snapshotDigest": digest_of("kepware")})
                self.assertEqual(code, 200)
                self.assertEqual(before, hashlib.sha256(sc.path(db).read_bytes()).hexdigest())
            finally:
                editor.close()

    def test_a_retry_after_the_clock_moved_returns_the_first_reply(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"editor.sqlite3"; editor = Editor(db); frozen = sc.now
            try:
                editor.call("/api/interpretations-start", {}); st = sc.status(db)
                editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": "i",
                                                            "files": {r: b64((F/CASES["sets"]["kepware"]/f).read_bytes()) for r, f in FILES.items()}})
                body = {"sidecarId": st["sidecarId"], "expectedRevision": 1, "idempotencyKey": "k", "snapshotDigest": digest_of("kepware"),
                        "target": {"type": "issue", "id": "u.k-alias"}, "decision": "hold", "reviewer": "r", "reason": "x", "evidenceRefs": []}
                sc.now = lambda: "2026-12-18T09:00:00Z"; first = editor.call("/api/interpretations-judge", body)
                sc.now = lambda: "2026-12-18T10:00:00Z"; again = editor.call("/api/interpretations-judge", body)
                self.assertEqual(first, again); self.assertEqual(sc.status(db)["revision"], 2)
            finally:
                sc.now = frozen; editor.close()

    def test_a_composed_decision_is_stored_like_a_sent_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"editor.sqlite3"; editor = Editor(db)
            try:
                editor.call("/api/interpretations-start", {}); st = sc.status(db)
                editor.call("/api/interpretations-import", {"sidecarId": st["sidecarId"], "expectedRevision": 0, "idempotencyKey": "i",
                                                            "files": {r: b64((F/CASES["sets"]["kepware"]/f).read_bytes()) for r, f in FILES.items()}})
                code, reply = editor.call("/api/interpretations-judge", {"sidecarId": st["sidecarId"], "expectedRevision": 1, "idempotencyKey": "k",
                                          "snapshotDigest": digest_of("kepware"), "target": {"type": "node", "id": "n.k-hint"}, "decision": "confirm",
                                          "reviewer": "r", "reason": "x", "evidenceRefs": []})
                self.assertEqual(code, 200)
                s = sc.status(db)["sets"][0]
                self.assertEqual((s["review"], [d["digest"] for d in s["decisions"]]), ("ok", [reply["document"]["digest"]]))
            finally:
                editor.close()


class Model(unittest.TestCase):
    def test_status_needs_the_same_target_type(self):
        import interpretation_review as rv
        d = {"body": {"target": {"type": "node", "id": "x.same"}, "decision": "confirm"}}
        self.assertEqual(rv._status(("edge", "x.same"), [d]), "open")
        self.assertEqual(rv._status(("node", "x.same"), [d]), "confirm")

    def test_the_last_assessment_of_an_endpoint_is_current(self):
        import interpretation_intake as ii, interpretation_review as rv
        k = F/CASES["sets"]["kepware"]
        docs = {r: ii.parse((k/f).read_text(encoding="utf-8")) for r, f in FILES.items()}
        load = lambda n: ii.parse((S2/n).read_text(encoding="utf-8"))
        decisions = [load("decisions/d1.json"), load("decisions/d2.json")]
        a1, a2 = load("assessments/a1.json"), load("assessments/a2.json")
        pins = {r: {"kind": d["kind"], "id": d["id"], "version": d["version"], "digest": d["digest"]} for r, d in docs.items()}
        out = rv.build(pins, 5, docs, decisions, [(a1["digest"], "n.k-d1-speed", a1), (a2["digest"], "n.k-d1-speed", a2)])
        self.assertEqual([e["assessment"]["digest"] for e in out["endpoints"] if e["nodeId"] == "n.k-d1-speed"], [a2["digest"]])


if __name__ == "__main__":
    unittest.main()
