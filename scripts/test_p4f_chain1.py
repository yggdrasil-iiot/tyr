"""P4-F C5a: the interpretation chain report. The oracle (fixtures/solution-intake/chain-1/oracle.json) was written
from the rules, the cases and the fixture documents by a separate author who did not read the implementation. The
xlsx workbook is checked against the HTML tables of the same state (as returns-2 does). Fixtures are synthetic."""
import base64, io, json, re, sys, unittest, zipfile
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_chain as ch, interpretation_sidecar as sc, generate_chain_1 as gen
import test_p4f_sidecar4 as t4, test_p4f_sidecar4_plans as tp
F = R/"fixtures/solution-intake"; S = F/"chain-1"
CASES = json.loads((S/"cases.json").read_text(encoding="utf-8"))
ORACLE = {c["id"]: c for c in json.loads((S/"oracle.json").read_text(encoding="utf-8"))["cases"]}
for _k in ("sets", "decisions", "wire"): t4.CASES[_k].update(CASES[_k])  # the gc27 sets of chain-converge; sidecar-4 keys unchanged


class Page(HTMLParser):
    """The paragraphs before the first section and each section's table as rows of cell texts."""
    def __init__(self):
        super().__init__(); self.paragraphs = []; self.tables = {}; self.section = None; self.row = None; self.cell = None; self.text = None
    def handle_starttag(self, tag, attrs):
        if tag == "section": self.section = dict(attrs)["id"]; self.tables[self.section] = []
        elif tag == "tr": self.row = []
        elif tag in ("td", "th"): self.cell = ""
        elif tag == "p" and self.section is None: self.text = ""
    def handle_endtag(self, tag):
        if tag in ("td", "th"): self.row.append(self.cell); self.cell = None
        elif tag == "tr": self.tables[self.section].append(self.row); self.row = None
        elif tag == "p" and self.text is not None: self.paragraphs.append(self.text); self.text = None
    def handle_data(self, data):
        if self.cell is not None: self.cell += data
        elif self.text is not None: self.text += data


def page(html):
    p = Page(); p.feed(html); return p


def mask(v):
    if isinstance(v, dict):
        return {k: ("<plan>" if k == "digest" and v.get("kind") == "conversion-plan" else mask(x)) for k, x in v.items()}
    if isinstance(v, list): return [mask(x) for x in v]
    return v


def workbook(raw):
    z = zipfile.ZipFile(io.BytesIO(raw)); names = re.findall(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode("utf-8")); out = {}
    for i, name in enumerate(names, 1):
        rows = []
        for row in re.findall(r"<row [^>]*>(.*?)</row>", z.read(f"xl/worksheets/sheet{i}.xml").decode("utf-8")):
            rows.append([unescape(x) for x in re.findall(r'<t xml:space="preserve">(.*?)</t>', row)])
        out[name] = rows
    return out


def body(step, sid):
    value = {"snapshotDigest": step["digestRaw"] if "digestRaw" in step else t4.snapshot_digest(step["set"]), "format": step["format"]}
    if step.get("extraKey"): value["note"] = "x"
    return value


def decisions_step(editor, step, sid):
    """A decisions step with `keyPrefix`: as the sidecar-4 decisions step, with idempotency keys <keyPrefix><n>."""
    rev = step["expectedRevision"]; code, reply = None, None
    for n, d in enumerate(json.loads((F/CASES["decisions"][step["set"]]).read_text(encoding="utf-8"))):
        code, reply = editor.call(t4.ROUTE["decision"], {"sidecarId": sid, "expectedRevision": rev, "idempotencyKey": step["keyPrefix"] + str(n),
                                                         "snapshotDigest": t4.snapshot_digest(step["set"]), "document": t4.b64(json.dumps(d, ensure_ascii=False).encode("utf-8"))})
        if code != 200: break
        rev = reply["revision"]
    return t4.observe("decisions", code, reply)


def chain_step(editor, step, sid):
    if step["op"] == "decisions" and "keyPrefix" in step: return decisions_step(editor, step, sid)
    if step["op"] != "chain": return None
    code, reply = editor.call("/api/interpretations-chain", body(step, sid))
    out = {"op": "chain", "http": code, "code": reply.get("code") if code != 200 else None}
    if code != 200: return out
    out["fileName"] = reply["fileName"]
    if step["format"] == "json": out["report"] = mask(json.loads(reply["content"]))
    elif step["format"] == "html":
        p = page(reply["content"]); out["paragraphs"] = [re.sub(r"[0-9a-f]{64}", "<sha256>", x) for x in p.paragraphs]; out["tables"] = p.tables
    else: out["sheets"] = list(workbook(base64.b64decode(reply["contentBase64"])))
    return out


def run_case(case, raw=None):
    """raw: a list that collects (format, reply) of every 200 chain step."""
    def extra(editor, step, sid):
        if raw is not None and step["op"] == "chain":
            code, reply = editor.call("/api/interpretations-chain", body(step, sid))
            if code == 200: raw.append((step["format"], reply))
        return chain_step(editor, step, sid)
    return tp.run_case(case, extra)


def case(cid): return next(c for c in CASES["cases"] if c["id"] == cid)


class OracleCases(unittest.TestCase):
    def test_generated_fixtures_are_current(self):
        for rel, text in gen.files().items(): self.assertEqual((S/rel).read_text(encoding="utf-8"), text, rel)

    def test_cases_match_the_oracle(self):
        self.maxDiff = None
        self.assertEqual([c["id"] for c in CASES["cases"]], list(ORACLE))
        for c in CASES["cases"]:
            with self.subTest(c["id"]):
                want = [{k: v for k, v in s.items() if k != "note"} for s in ORACLE[c["id"]]["steps"]]
                self.assertEqual(run_case(c), want)


class Files(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = []; run_case(case("chain-read-only"), cls.raw)
        cls.by = {fmt: reply for fmt, reply in cls.raw}

    def test_the_sha256_is_of_the_bytes(self):
        import hashlib
        for fmt, r in self.by.items():
            data = base64.b64decode(r["contentBase64"]) if fmt == "xlsx" else r["content"].encode("utf-8")
            self.assertEqual(r["sha256"], hashlib.sha256(data).hexdigest(), fmt)

    def test_html_and_xlsx_name_the_json_sha256(self):
        js = self.by["json"]["sha256"]
        self.assertIn(f"JSON 보고서 sha256 {js}", self.by["html"]["content"])
        info = workbook(base64.b64decode(self.by["xlsx"]["contentBase64"]))["info"]
        self.assertIn(["JSON 보고서 sha256", js], info)

    def test_the_workbook_holds_the_html_tables(self):
        sheets = workbook(base64.b64decode(self.by["xlsx"]["contentBase64"]))
        tables = page(self.by["html"]["content"]).tables
        self.assertEqual(list(sheets), ["info"] + list(tables))
        for sid, rows in tables.items(): self.assertEqual(sheets[sid], rows, sid)
        self.assertEqual(sheets["info"][2], ["상태", ch.STATEMENT])

    def test_the_html_is_static(self):
        h = self.by["html"]["content"]
        self.assertTrue(h.startswith("<!DOCTYPE html>"))
        for bad in ("<script", " src=", "<link", "http://", "https://"): self.assertNotIn(bad, h)
        self.assertEqual(h.count("<style>"), 1)

    def test_json_is_sorted_with_one_space(self):
        text = self.by["json"]["content"]; m = json.loads(text)
        self.assertEqual(text, json.dumps(m, ensure_ascii=False, sort_keys=True, indent=1) + "\n")

    def test_the_same_state_gives_the_same_bytes(self):
        again = []; run_case(case("chain-read-only"), again)
        self.assertEqual([(f, r["sha256"]) for f, r in again], [(f, r["sha256"]) for f, r in self.raw])

    def test_text_is_escaped(self):
        m = {"snapshot": {"kind": "k", "id": "<a&b>", "version": "1", "digest": "d"}, "bundle": {"kind": "k", "id": "i", "version": "1", "digest": "d"},
             "profile": {"kind": "k", "id": "i", "version": "1", "digest": "d"}, "set": {"integrity": "ok", "review": "ok"}, "sidecarRevision": 1,
             "contracts": [{"contract": {"id": 'c"<x>', "contractVersion": "2.3.0"}, "integrity": "ok", "check": "ok", "endpoint": "e", "captureScope": "s",
                            "closureNodes": ["n"], "businessFit": "confirmed", "runs": [], "plans": [],
                            "context": {"document": {"id": "ctx"}, "check": "ok", "fields": [{"field": "businessDefinition", "value": "<b>&", "status": "confirmed",
                                                                                              "evidenceBasis": None, "reviewer": None}]}}], "damaged": []}
        h = ch.to_html(m, "0" * 64)
        self.assertNotIn("<a&b>", h); self.assertNotIn("<b>&", h); self.assertIn("&lt;b&gt;&amp;", h)
        self.assertEqual(page(h).tables["meaning"][1], ["c\"<x>", "ctx", "businessDefinition", "<b>&", "confirmed", "-", "-"])



def reports(cid): return [s["report"] for s in run_case(case(cid)) if "report" in s]


class Scope(unittest.TestCase):
    def test_two_products_name_one_context(self):
        pio, kep = reports("chain-converge")
        self.assertNotEqual(pio["snapshot"]["digest"], kep["snapshot"]["digest"])
        [a], [b] = pio["contracts"], kep["contracts"]
        self.assertNotEqual(a["contract"]["id"], b["contract"]["id"])
        self.assertEqual(a["context"]["document"], b["context"]["document"])
        self.assertEqual(a["context"]["fields"], b["context"]["fields"])

    def test_a_report_holds_only_its_snapshot(self):
        pio, g211 = reports("chain-other-set")
        self.assertEqual((pio["contracts"], pio["damaged"]), ([], []))
        self.assertEqual(len(g211["contracts"]), 1); self.assertEqual(len(g211["damaged"]), 1)


if __name__ == "__main__": unittest.main()
