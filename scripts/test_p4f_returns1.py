"""P4-F B3a: the JSON report and the static HTML definition document (fixtures/solution-intake/returns-1/RULES.md).

The oracle (returns-1/oracle.json) was written from the rules, the cases and the fixture documents by a separate author
who did not read the implementation. Each case runs on a fresh workspace database with a real server and a frozen clock.
"""
import hashlib, json, re, sys, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_sidecar as sc
from test_p4f_sidecar1 import Editor, FILES
from test_p4f_sidecar2 import b64, tamper

F = R/"fixtures/solution-intake"; T = F/"returns-1"; S2 = F/"sidecar-2"
CASES = json.loads((T/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((T/"oracle.json").read_text(encoding="utf-8"))["cases"]}
FROZEN = "2026-12-18T09:00:00Z"


def digest_of(name): return json.loads((F/CASES["sets"][name]/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"]


class Tables(HTMLParser):
    """Section id -> rows of cell texts, plus every tag and attribute seen."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.sections = {}; self.section = None; self.row = None; self.cell = None
        self.tbody = False; self.tags = []; self.styles = []; self.in_style = False; self.text = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "section": self.section = dict(attrs)["id"]; self.sections[self.section] = []
        elif tag == "tbody": self.tbody = True
        elif tag == "tr" and self.tbody: self.row = []
        elif tag == "td" and self.row is not None: self.cell = []
        elif tag == "style": self.in_style = True

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None: self.row.append("".join(self.cell)); self.cell = None
        elif tag == "tr" and self.row is not None: self.sections[self.section].append(self.row); self.row = None
        elif tag == "tbody": self.tbody = False
        elif tag == "style": self.in_style = False

    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)
        if self.in_style: self.styles.append(data)
        self.text.append(data)


def parse(html):
    p = Tables(); p.feed(html); p.close(); return p


def run_case(case, tmp, raw=False):
    db = Path(tmp)/"editor.sqlite3"; editor = Editor(db); seen = []; frozen, sc.now = sc.now, lambda: FROZEN
    try:
        assert editor.call("/api/interpretations-start", {})[0] == 200
        for i, step in enumerate(case["steps"]):
            st = sc.status(db)
            if "harness" in step:
                d = st["sets"][0]["snapshot"]["digest"]
                tamper(sc.path(db), "SELECT document_sha256 FROM decisions WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (d,)); continue
            keyed = {"sidecarId": st["sidecarId"], "expectedRevision": st["revision"], "idempotencyKey": f"j{i}"}
            if "import" in step:
                code, _ = editor.call("/api/interpretations-import", dict(keyed, files={r: b64((F/CASES["sets"][step["import"]]/f).read_bytes()) for r, f in FILES.items()}))
            elif "decision" in step or "assessment" in step:
                kind = "decision" if "decision" in step else "assessment"
                code, _ = editor.call(f"/api/interpretations-{kind}", dict(keyed, snapshotDigest=digest_of("kepware"), document=b64((S2/step[kind]).read_bytes())))
            elif "judge" in step:
                code, _ = editor.call("/api/interpretations-judge", dict(keyed, snapshotDigest=digest_of(step.get("snapshot", "kepware")), **step["judge"]))
            else:
                r = step["return"]
                body = r["raw"] if "raw" in r else {"snapshotDigest": digest_of(r.get("snapshot", "kepware")), "format": r["format"]}
                code, reply = editor.call("/api/interpretations-return", body)
                out = {"step": i, "http": code, "code": reply.get("code") if code != 200 else None}
                if code == 200:
                    if raw: out["reply"] = reply; out["jsonTwin"] = editor.call("/api/interpretations-return", dict(body, format="json"))[1]
                    marks = {d["digest"]: f"#{k + 1}" for s in sc.status(db)["sets"] for k, d in enumerate(s["decisions"])}
                    out.update(fileName=reply["fileName"], mediaType=reply["mediaType"])
                    if body["format"] == "json":
                        doc = json.loads(reply["content"])
                        for d in doc["decisions"]: d["digest"] = marks[d["digest"]]
                        out["json"] = doc
                    elif body["format"] == "html":
                        out["html"] = parse(reply["content"]).sections
                seen.append(out); continue
            assert code == 200, step
    finally:
        sc.now = frozen; editor.close()
    return seen


class OracleCases(unittest.TestCase):
    def test_cases_match_the_oracle(self):
        self.assertEqual(sorted(ORACLE), sorted(c["id"] for c in CASES["cases"]))
        for case in CASES["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                expected = [{k: v for k, v in r.items() if k != "note"} for r in ORACLE[case["id"]]["replies"]]
                self.assertEqual(run_case(case, tmp), expected)


class Files(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.replies = [r for r in run_case(CASES["cases"][0], tmp, raw=True) if r["http"] == 200]

    def test_sha256_names_the_bytes(self):
        for r in self.replies:
            self.assertEqual(r["reply"]["sha256"], hashlib.sha256(r["reply"]["content"].encode("utf-8")).hexdigest())

    def test_html_names_the_json_report_of_the_same_state(self):
        for r in self.replies:
            if r["reply"]["mediaType"].startswith("text/html"):
                self.assertIn(f'JSON 보고서 sha256 {r["jsonTwin"]["sha256"]}', "".join(parse(r["reply"]["content"]).text))

    def test_json_is_sorted_and_indented_by_one(self):
        for r in self.replies:
            if r["reply"]["mediaType"] == "application/json":
                c = r["reply"]["content"]
                self.assertEqual(c, json.dumps(json.loads(c), ensure_ascii=False, sort_keys=True, indent=1) + "\n")

    def test_html_is_static_and_escaped(self):
        for r in self.replies:
            c = r["reply"]["content"]
            if not r["reply"]["mediaType"].startswith("text/html"): continue
            self.assertTrue(c.startswith("<!DOCTYPE html>"))
            p = parse(c)
            self.assertNotIn("script", [t for t, _ in p.tags])
            for t, a in p.tags:
                self.assertNotIn("src", a, t)
                if "href" in a: self.assertTrue(a["href"].startswith("#"), a)
            self.assertLessEqual([t for t, _ in p.tags].count("style"), 1)
            self.assertFalse(re.search(r"@import|url\(", "".join(p.styles)))
            self.assertNotIn("<b>", c); self.assertNotIn("<a>", c); self.assertIn("&lt;b&gt;", c)


if __name__ == "__main__":
    unittest.main()
