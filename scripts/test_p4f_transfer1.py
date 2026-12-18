"""P4-F B4a: revision transfers stored in the sidecar (fixtures/solution-intake/transfer-1/RULES.md).

The oracle (transfer-1/oracle.json) was written from the rules, the SI11 rules and oracles and the fixture documents by
a separate author who did not read the implementation. Each case runs on a fresh workspace database with a real server
and a frozen clock.
"""
import json, re, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_sidecar as sc
import interpretation_transfer as tr
from test_p4f_sidecar1 import Editor, FILES
from test_p4f_sidecar2 import b64

F = R/"fixtures/solution-intake"; T = F/"transfer-1"; REV = F/"revision-1.1.0"; ED = F/"editor-2.0.0/valid"
CASES = json.loads((T/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((T/"oracle.json").read_text(encoding="utf-8"))["cases"]}
FROZEN = "2026-12-18T09:00:00Z"


def digest_of(name):
    if name == "unknown": return "0" * 64
    return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]


def raw_set(name): return {r: (F/CASES["sets"][name]/f).read_bytes() for r, f in FILES.items()}


def mask(reply):
    """cases.json: the digest of a review-transfer pin and of every carried copy is '#'."""
    def walk(x):
        if isinstance(x, list): return [walk(v) for v in x]
        if not isinstance(x, dict): return x
        out = {k: walk(v) for k, v in x.items()}
        if out.get("kind") == "review-transfer" and "digest" in out: out["digest"] = "#"
        if isinstance(out.get("carried"), list):
            for c in out["carried"]: c["to"]["digest"] = "#"
        return out
    return walk(reply)


def reduced(reply):
    out = {k: reply[k] for k in ("state", "schemaVersion") if k in reply}
    if reply.get("state") == "ready":
        out.update(revision=reply["revision"], sets=len(reply["sets"]), backups=[re.sub(r"[0-9a-f]{12}(?=\.sqlite3$)", "x" * 12, b) for b in reply["backups"]])
    return out


def edit(p):
    """cases.json 'tamper-transfer': one byte of the declared reason, so the record still parses."""
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(p)) as c:
        h = c.execute("SELECT document_sha256 FROM transfers ORDER BY seq LIMIT 1").fetchone()[0]
        body = c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()[0]
        assert body.count(b"same synthetic site") == 1
        for name, in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'blobs_%'").fetchall(): c.execute(f"DROP TRIGGER {name}")
        c.execute("UPDATE blobs SET body=? WHERE sha256=?", (body.replace(b"same synthetic site", b"Same synthetic site"), h)); c.commit()


def run_case(case, tmp):
    db = Path(tmp)/"editor.sqlite3"; editor = Editor(db); seen = []; frozen, sc.now = sc.now, lambda: FROZEN
    try:
        assert editor.call("/api/interpretations-start", {})[0] == 200
        for i, step in enumerate(case["steps"]):
            if step.get("harness") == "tamper-transfer":
                edit(sc.path(db)); continue
            if step.get("harness") == "create-v2":
                sc.path(db).unlink(); sc._create(editor.store, 2, [raw_set("s1")]); continue
            st = sc.status(db); keyed = lambda key: {"sidecarId": st["sidecarId"], "expectedRevision": st["revision"], "idempotencyKey": key}
            out = {"step": i}
            if "status" in step or "migrate" in step:
                code, reply = editor.call("/api/interpretations-migrate", {}) if "migrate" in step else editor.call("/api/interpretations")
                out.update(http=code, code=reply.get("code") if code != 200 else None)
                if code == 200: out["reply"] = reduced(reply)
                seen.append(out); continue
            if "read" in step:
                code, reply = editor.call("/api/interpretations-transfers", {"snapshotDigest": digest_of(step["read"])})
                out.update(http=code, code=reply.get("code") if code != 200 else None)
                if code == 200: out["reply"] = mask(reply)
                seen.append(out); continue
            if "transfer" in step:
                t = step["transfer"]
                if "rawDeclaration" in t: declaration = t["rawDeclaration"]
                else:
                    declaration = json.loads((REV/t["input"]).read_text(encoding="utf-8")); declaration.pop("workspace")
                    declaration.update(t.get("declarationPatch", {}))
                body = dict(keyed(t.get("key", f"t{i}")), fromDigest=digest_of(t["from"]), toDigest=t.get("toDigest", digest_of(t["to"])), declaration=declaration)
                if "expectedRevision" in t: body["expectedRevision"] = t["expectedRevision"]
                code, reply = editor.call("/api/interpretations-transfer", body)
                out.update(http=code, code=reply.get("code") if code != 200 else None)
                if code == 200: out["reply"] = mask(reply)
                seen.append(out); continue
            if "import" in step:
                code, reply = editor.call("/api/interpretations-import", dict(keyed(f"i{i}"), files={r: b64(v) for r, v in raw_set(step["import"]).items()}))
            elif "decision" in step or "assessment" in step:
                kind = "decision" if "decision" in step else "assessment"
                code, reply = editor.call(f"/api/interpretations-{kind}", dict(keyed(f"d{i}"), snapshotDigest=digest_of("s1"), document=b64((ED/f"{step[kind]}.json").read_bytes())))
            else:
                j = step["judge"]
                code, reply = editor.call("/api/interpretations-judge", dict(keyed(f"j{i}"), snapshotDigest=digest_of(j["snapshot"]), **{k: v for k, v in j.items() if k != "snapshot"}))
            out.update(http=code, code=reply.get("code") if code != 200 else None)
            if code == 200: out["revision"] = reply["revision"]
            seen.append(out)
    finally:
        sc.now = frozen; editor.close()
    return seen


def agree(got, want):
    """'?' in the oracle stands for a digest its author could not compute without the implementation (ORACLE-NOTES.md)."""
    if want == "?": return isinstance(got, str) and re.fullmatch(r"[0-9a-f]{64}", got) is not None
    if isinstance(want, dict): return isinstance(got, dict) and set(got) == set(want) and all(agree(got[k], want[k]) for k in want)
    if isinstance(want, list): return isinstance(got, list) and len(got) == len(want) and all(agree(a, b) for a, b in zip(got, want))
    return got == want


class OracleCases(unittest.TestCase):
    def test_cases_match_the_oracle(self):
        self.assertEqual(sorted(ORACLE), sorted(c["id"] for c in CASES["cases"]))
        for case in CASES["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                want = [{k: v for k, v in r.items() if k != "note"} for r in ORACLE[case["id"]]["replies"]]
                got = run_case(case, tmp)
                self.assertEqual(len(got), len(want))
                for g, w in zip(got, want): self.assertTrue(agree(g, w), f"{json.dumps(g)[:600]}\n!=\n{json.dumps(w)[:600]}")


class Chain(unittest.TestCase):
    def test_carried_ids_keep_one_suffix(self):
        d = ii.load(ED/"decision-1.json"); s2, s3 = [ii.load(REV/p/"s2"/FILES["snapshot"]) for p in ("01-reorder", "03-rename")]
        once = tr._carry(d, s2, "c2.temp-scale", None); twice = tr._carry(once, s3, "c2.temp-scale", None)
        self.assertEqual(once["id"], d["id"] + ".carried." + s2["digest"][:12])
        self.assertEqual(twice["id"], d["id"] + ".carried." + s3["digest"][:12])
        many = once
        for _ in range(40): many = tr._carry(many, s3, "c2.temp-scale", None)
        self.assertLessEqual(len(many["id"]), 200); ii.check(many)

    def test_stored_rows_cannot_change(self):
        import sqlite3
        from contextlib import closing
        case = next(c for c in CASES["cases"] if c["id"] == "damaged-record")
        with tempfile.TemporaryDirectory() as tmp:
            run_case({"steps": case["steps"][:4]}, tmp)
            with closing(sqlite3.connect(sc.path(Path(tmp)/"editor.sqlite3"))) as c:
                for sql in ("UPDATE transfers SET digest='x'", "DELETE FROM transfers"):
                    with self.assertRaises(sqlite3.DatabaseError): c.execute(sql)

    def head(self): return next(c for c in CASES["cases"] if c["id"] == "damaged-record")["steps"][:4]

    def test_later_source_inputs_keep_the_record_ok(self):
        """RULES.md: the view recomputes from the inputs stored before the transfer revision, so a later source
        decision does not make an intact record damaged."""
        with tempfile.TemporaryDirectory() as tmp:
            seen = run_case({"steps": self.head() + [{"decision": "decision-2"}, {"read": "s2"}]}, tmp)
            self.assertIsNotNone(seen[-2]["revision"])
            self.assertEqual(seen[-1]["reply"]["incoming"]["integrity"], "ok")

    def test_view_recomputes_from_the_stored_rows(self):
        """A record whose own bytes are intact is damaged once the carried copies it lists are not the stored ones."""
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"editor.sqlite3"; run_case({"steps": self.head()}, tmp)
            with closing(sqlite3.connect(sc.path(db))) as c:
                for name, in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'decisions_%'").fetchall(): c.execute(f"DROP TRIGGER {name}")
                self.assertGreater(c.execute("DELETE FROM decisions WHERE snapshot_digest=?", (digest_of("s2"),)).rowcount, 0); c.commit()
            editor = Editor(db)
            try: code, reply = editor.call("/api/interpretations-transfers", {"snapshotDigest": digest_of("s2")})
            finally: editor.close()
            self.assertEqual(code, 200)
            self.assertEqual(reply["incoming"]["integrity"], "damaged")
            self.assertNotEqual(reply["incoming"]["transfer"], None)


if __name__ == "__main__":
    unittest.main()
