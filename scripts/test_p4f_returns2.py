"""P4-F B3b: the xlsx comparison sheet (fixtures/solution-intake/returns-2/RULES.md).

Its expectations are the HTML tables of fixtures/solution-intake/returns-1/oracle.json, written independently of the
implementation: the workbook is the same projection laid out as sheets. The workbook is also read back with Tyr's own
bounded xlsx reader (scripts/import_files.py), which refuses formulas in headers, external parts and unsafe paths.
"""
import base64, html, io, json, re, sys, tempfile, unittest, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_returns as rt
import import_files
import test_p4f_returns1 as r1

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
SHEETS = ["info", "pins", "summary", "endpoints", "generation", "claims", "references", "issues", "unresolved", "assessments", "decisions"]


def with_format(case, fmt):
    case = json.loads(json.dumps(case))
    for s in case["steps"]:
        if "return" in s and "format" in s["return"]: s["return"]["format"] = fmt
    return case


def workbook(raw):
    z = zipfile.ZipFile(io.BytesIO(raw)); out = {}
    names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).findall("s:sheets/s:sheet", NS)]
    for i, name in enumerate(names, 1):
        rows = []
        for row in ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml")).findall("s:sheetData/s:row", NS):
            rows.append(["".join(c.find("s:is", NS).itertext()) for c in row.findall("s:c", NS)])
        out[name] = rows
    return names, out


def replies(case, fmt):
    with tempfile.TemporaryDirectory() as tmp:
        return [r for r in r1.run_case(with_format(case, fmt), tmp, raw=True) if r["http"] == 200]


class Workbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {}
        for case in r1.CASES["cases"]:
            if any("html" in r for r in r1.ORACLE[case["id"]]["replies"]):
                cls.cases[case["id"]] = (replies(case, "xlsx"), replies(case, "html"))

    def test_sheets_hold_the_oracle_tables(self):
        for cid, (xs, _) in self.cases.items():
            expected = [r["html"] for r in r1.ORACLE[cid]["replies"] if "html" in r]
            self.assertEqual(len(expected), 1); self.assertEqual(len(xs), 2)
            for x, tables in ((x, expected[0]) for x in xs):
                names, sheets = workbook(base64.b64decode(x["reply"]["contentBase64"]))
                self.assertEqual(names, SHEETS)
                self.assertEqual({k: v[1:] for k, v in sheets.items() if k != "info"}, tables, cid)

    def test_header_rows_are_the_html_headers(self):
        for cid, (xs, hs) in self.cases.items():
            for x, h in zip(xs, hs):
                _, sheets = workbook(base64.b64decode(x["reply"]["contentBase64"]))
                heads = re.findall(r'<section id="([a-z]+)"><h2>[^<]*</h2><table><thead><tr>(.*?)</tr>', h["reply"]["content"])
                self.assertEqual(len(heads), 10)
                for sid, row in heads:
                    self.assertEqual(sheets[sid][0], [html.unescape(t) for t in re.findall(r"<th>(.*?)</th>", row)], sid)

    def test_info_names_the_json_report_and_the_statement(self):
        for cid, (xs, _) in self.cases.items():
            for x in xs:
                _, sheets = workbook(base64.b64decode(x["reply"]["contentBase64"]))
                info = dict(sheets["info"][1:])
                self.assertEqual(info["JSON 보고서 sha256"], x["jsonTwin"]["sha256"])
                self.assertEqual(info["상태"], rt.STATEMENT)
                self.assertEqual(sheets["info"][0], ["항목", "값"])

    def test_reply_names_the_bytes_and_the_file(self):
        import hashlib
        for cid, (xs, _) in self.cases.items():
            for x in xs:
                raw = base64.b64decode(x["reply"]["contentBase64"])
                self.assertEqual(x["reply"]["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertTrue(x["reply"]["fileName"].endswith(".xlsx")); self.assertNotIn("content", x["reply"])
                self.assertEqual(x["reply"]["mediaType"], rt.FORMATS["xlsx"])

    def test_every_cell_is_an_inline_string_and_nothing_else_is_packed(self):
        for cid, (xs, _) in self.cases.items():
            raw = base64.b64decode(xs[0]["reply"]["contentBase64"]); z = zipfile.ZipFile(io.BytesIO(raw))
            self.assertEqual(sorted(z.namelist()), sorted(["[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels"]
                                                         + [f"xl/worksheets/sheet{i}.xml" for i in range(1, 12)]))
            for n in z.namelist():
                if n.startswith("xl/worksheets/"):
                    cells = ET.fromstring(z.read(n)).findall("s:sheetData/s:row/s:c", NS)
                    self.assertTrue(cells and all(c.get("t") == "inlineStr" for c in cells))
                    self.assertFalse(ET.fromstring(z.read(n)).findall(".//s:f", NS))
            self.assertNotIn(b"TargetMode", z.read("xl/_rels/workbook.xml.rels"))

    def test_the_same_state_gives_the_same_bytes(self):
        case = next(c for c in r1.CASES["cases"] if c["id"] == "kepware-reviewed")
        a, b = replies(case, "xlsx"), replies(case, "xlsx")
        self.assertEqual([x["reply"]["sha256"] for x in a], [x["reply"]["sha256"] for x in b])

    def test_tyr_reads_the_workbook_back(self):
        for cid, (xs, _) in self.cases.items():
            raw = base64.b64decode(xs[0]["reply"]["contentBase64"])
            rows, cells = import_files.xlsx(raw)
            self.assertFalse(any(r.get("_formula") for r, _ in rows))
            self.assertEqual(cells[("info", "B2")]["value"], "설정 기반 데이터 정의서 대조표")


class Cells(unittest.TestCase):
    def test_text_that_looks_like_a_formula_stays_text(self):
        xml = rt._sheet([["=1+1", "+cmd", "-2", "@x"]])
        cells = ET.fromstring(xml).findall("s:sheetData/s:row/s:c", NS)
        self.assertEqual([c.get("t") for c in cells], ["inlineStr"] * 4)
        self.assertEqual(["".join(c.itertext()) for c in cells], ["=1+1", "+cmd", "-2", "@x"])

    def test_characters_outside_xml_are_replaced(self):
        cell = ET.fromstring(rt._sheet([["a\x07b\x00c"]])).find("s:sheetData/s:row/s:c", NS)
        self.assertEqual("".join(cell.itertext()), "a�b�c")


if __name__ == "__main__":
    unittest.main()
