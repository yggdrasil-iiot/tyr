"""TY-01: the shared quality inputs Q01-Q11 through Tyr's preview, compared with Vor's usability under the same policy.

The preview runs on fixtures/command-binding/workspace.json, mixer1-mapping/temp: the binding Vor reads, with the same
temporal policy as Vor's own fixture release. Each Q input (OPC UA status code, value, source time in the plan's relative
coordinates) is converted to Tyr's five-field virtual sample; T goes into evaluationContext.at and triggerSequence is
set explicitly. A value standard JSON cannot carry is refused at conversion, with the reason recorded, and never reaches
the preview. Vor's side is the expectation in fixtures/ty01/q-cases.json, copied from Vor's tests (Vor is not imported).

The last class checks the policy at both entry points: saving a workspace and exporting a submission. An unsupported
temporal policy must give zero saves, zero submissions and a reason.
"""
import json, math, re, sqlite3, sys, tempfile, threading, unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import preview, publication, sample_quality, server

Q = json.loads((R/"fixtures/ty01/q-cases.json").read_text(encoding="utf-8"))
WORKSPACE = R/"fixtures/command-binding/workspace.json"
SET, MAPPING, SOURCE, OTHER_SET, OTHER_MAPPING, OTHER_SOURCE = "mixer1-mapping", "temp", "mixer1-temp", "mixer2-mapping", "temp-mixer2", "mixer2-temp"
T = datetime.fromisoformat(Q["T"])
RFC3339 = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}\+00:00")
EVALUATION = {"at": Q["T"], "triggerSequence": None}


def workspace(): return server.contracts.load(WORKSPACE)


def at(x):
    """The plan's relative coordinate x as an RFC 3339 instant with an explicit UTC offset."""
    return (T + timedelta(milliseconds=x - Q["coordinateOfT"])).isoformat(timespec="milliseconds")


def quality(status):
    """OPC UA StatusCode severity bits: 00 good, 01 uncertain, 10 and 11 bad. No status code, no quality."""
    return None if status is None else ("good", "uncertain", "bad", "bad")[(status >> 30) & 3]


def convert(q):
    """One Q input as (sample or None, conversion record). A read failure yields no sample; a non-finite value is
    refused here, because standard JSON cannot carry it, and the record names its kind as a string."""
    if "read" in q: return None, {"converted": False, "reason": "read-failed", "detail": q["read"]}
    value = q["value"]
    if isinstance(value, dict):
        value = {"NaN": math.nan, "+Infinity": math.inf, "-Infinity": -math.inf}[value["nonFinite"]]
    if isinstance(value, float) and not math.isfinite(value):
        return None, {"converted": False, "reason": "invalid-value",
                      "valueKind": "NaN" if math.isnan(value) else ("+Infinity" if value > 0 else "-Infinity")}
    sample = {"value": None if value is None else {"typedValue": value}, "quality": quality(q["status"]),
              "sourceTimestamp": None if q["t"] is None else at(q["t"]), "serverTimestamp": at(Q["coordinateOfT"]),
              "sequence": None}
    return sample, {"converted": True}


class Conversion(unittest.TestCase):
    def test_five_fields_rfc3339_with_offset_and_three_qualities(self):
        for c in Q["cases"]:
            sample, record = convert(c["input"])
            json.dumps(record, allow_nan=False)
            if sample is None: continue
            with self.subTest(c["id"]):
                self.assertEqual(set(sample), {"value", "quality", "sourceTimestamp", "serverTimestamp", "sequence"})
                for key in ("sourceTimestamp", "serverTimestamp"):
                    if sample[key] is not None:
                        self.assertRegex(sample[key], RFC3339); sample_quality.timestamp(sample[key])
                self.assertIn(sample["quality"], ("good", "uncertain", "bad") if c["input"]["status"] is not None else (None,))
                json.dumps(sample, allow_nan=False)

    def test_coordinates(self):
        self.assertEqual(at(100000), "2026-12-16T00:00:00.000+00:00")
        self.assertEqual(at(94999), "2026-12-15T23:59:54.999+00:00")
        self.assertEqual(at(100001), "2026-12-16T00:00:00.001+00:00")

    def test_non_finite_values_refused_at_conversion_with_reason(self):
        kinds = []
        for c in Q["cases"]:
            if c["id"].startswith("Q10"):
                sample, record = convert(c["input"])
                self.assertIsNone(sample); self.assertEqual(record["reason"], "invalid-value"); kinds.append(record["valueKind"])
        self.assertEqual(kinds, ["NaN", "+Infinity", "-Infinity"])

    def test_policy_is_the_one_vor_reads(self):
        binding = next(b for m in workspace()["mappings"] if m["id"] == SET for b in m["mappings"] if b["mappingId"] == MAPPING)
        self.assertEqual(binding["temporalPolicy"], Q["policy"])


class Preview(unittest.TestCase):
    """Each Q case once: Tyr's usability and codes, then the same usability as Vor's under the same policy."""
    def run_case(self, c, calls):
        sample, record = convert(c["input"])
        if not record["converted"] and record["reason"] == "invalid-value":
            return {"usable": False, "codes": ["conversion:invalid-value"], "report": None}
        samples = {} if sample is None else {SOURCE: sample}
        calls.append(c["id"])
        r = preview.run(workspace(), SET, MAPPING, samples, 1, dict(EVALUATION))
        json.dumps(r, allow_nan=False)
        errors = sorted({i["code"] for i in r["issues"] if i["severity"] == "error"})
        return {"usable": r["quality"] != "bad" and r["result"] is not None, "codes": errors, "report": r}

    def test_cases(self):
        calls, rows = [], []
        for c in Q["cases"]:
            with self.subTest(c["id"]):
                got = self.run_case(c, calls)
                self.assertEqual(got["usable"], c["tyr"]["usable"], got["codes"])
                self.assertTrue(set(c["tyr"]["codes"]) <= set(got["codes"]), (c["tyr"]["codes"], got["codes"]))
                if got["usable"]:
                    # A usable answer has no error and no warning; a declared decimal that Float64 cannot hold exactly
                    # (42.6) is reported as a precision loss, which leaves the answer usable but marks it uncertain.
                    self.assertEqual(got["codes"], [])
                    self.assertEqual({i["code"] for i in got["report"]["issues"]} - {"loss.input-precision"}, set())
                    self.assertEqual(got["report"]["quality"], "uncertain" if got["report"]["issues"] else "good")
                    self.assertEqual(got["report"]["result"]["unit"], {"status": "known", "code": "Cel"})
                    self.assertEqual(float(got["report"]["result"]["value"]), c["input"]["value"])
                else:
                    self.assertTrue(got["report"] is None or got["report"]["result"] is None)
                self.assertEqual(got["usable"], c["vor"]["usable"], "Tyr and Vor disagree on usability")
                if not got["usable"]:
                    vor_reasons = {v for code in c["tyr"]["codes"] for v in Q["correspondence"][code]}
                    self.assertIn(c["vor"]["reason"], vor_reasons)
                rows.append((c["id"], got["usable"]))
        self.assertEqual(len(rows), len(Q["cases"]))
        self.assertNotIn("Q10-NaN", calls)  # refused at conversion, never previewed
        self.assertEqual(sum(1 for _, u in rows if u), 5)  # Q01, Q02 x2, Q03, Q06-5000

    def test_q11_good_and_bad_reported_together(self):
        """Q11: one normal and one Bad node in one assembly. Both rows are reported, the assembly is bad."""
        good, _ = convert({"status": 0, "value": 42.0, "t": 99000})
        bad, _ = convert({"status": 2147483648, "value": 42.0, "t": 99000})
        w = workspace(); binding = next(b for m in w["mappings"] if m["id"] == SET for b in m["mappings"] if b["mappingId"] == MAPPING)
        _, trace, issues, temporal = sample_quality.assess(w, binding, {SOURCE: good, OTHER_SOURCE: bad}, dict(EVALUATION), [SOURCE, OTHER_SOURCE])
        rows = {row["sourceId"]: row["issues"] for row in temporal["inputs"]}
        self.assertEqual(rows, {SOURCE: [], OTHER_SOURCE: ["quality.bad-input"]})
        self.assertEqual(temporal["assemblyQuality"], "bad")
        # Per binding, the good node stays usable and the bad one does not.
        a = preview.run(w, SET, MAPPING, {SOURCE: good}, 1, dict(EVALUATION))
        b = preview.run(w, OTHER_SET, OTHER_MAPPING, {OTHER_SOURCE: bad}, 1, dict(EVALUATION))
        self.assertEqual((a["quality"], b["quality"], b["result"]), ("good", "bad", None))

    def test_trigger_sequence_must_be_explicit(self):
        sample, _ = convert({"status": 0, "value": 42.0, "t": 99000})
        r = preview.run(workspace(), SET, MAPPING, {SOURCE: sample}, 1, {"at": Q["T"]})
        self.assertEqual(r["quality"], "bad"); self.assertIn("time.evaluation-invalid", {i["code"] for i in r["issues"]})

    def test_t_is_the_evaluation_clock(self):
        sample, _ = convert({"status": 0, "value": 42.0, "t": 99000})
        r = preview.run(workspace(), SET, MAPPING, {SOURCE: sample}, 1, dict(EVALUATION))
        self.assertEqual(r["dataValue"]["evaluatedAt"], Q["T"]); self.assertEqual(r["temporal"]["inputs"][0]["ageMs"], "1000")

    def test_non_finite_value_that_skips_conversion_is_not_usable(self):
        """A converter that let NaN through would still get no usable answer: the preview raises instead."""
        sample, _ = convert({"status": 0, "value": 42.0, "t": 99000}); sample["value"] = {"typedValue": math.nan}
        with self.assertRaises(ValueError):preview.run(workspace(), SET, MAPPING, {SOURCE: sample}, 1, dict(EVALUATION))


UNSUPPORTED = [("uncertainInput", "accept"), ("futureToleranceMs", 1000), ("missingInput", "hold-last"), ("maxAgeMs", 86400001)]


class Policy(unittest.TestCase):
    """An unsupported temporal policy: zero saves through PUT /api/workspace, zero submissions through
    POST /api/submissions (the stored workspace is planted with the policy directly in SQLite, as an older build or a
    hand edit could leave it), and a reason in each response."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.db = Path(self.tmp.name)/"editor.sqlite3"
        self.store = server.Store(self.db); self.store.migrate(0, {}); self.store.save(1, workspace())
        self.http = server.make_server(self.store, 0); threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def tearDown(self): self.http.shutdown(); self.http.server_close(); self.tmp.cleanup()

    def call(self, path, body):
        req = Request(f"http://127.0.0.1:{self.http.server_port}{path}", data=json.dumps(body).encode(), method="PUT",
                      headers={"Content-Type": "application/json", "X-Tyr-Editor": "1"})
        try:
            with urlopen(req) as r: return r.status, json.load(r)
        except HTTPError as e: return e.code, json.load(e)

    def counts(self):
        with closing(sqlite3.connect(self.db)) as c:
            rev = c.execute("SELECT revision FROM workspace WHERE id=1").fetchone()[0]
            subs = c.execute("SELECT COUNT(*) FROM mapping_submissions").fetchone()[0]
        folders = list(self.db.with_suffix(".submissions").glob("*")) if self.db.with_suffix(".submissions").exists() else []
        return rev, subs, len(folders)

    def export(self, revision, id):
        return self.call("/api/submissions", {"revision": revision, "id": id, "streamId": "line1", "proposedBy": "proposer",
                                              "mappingSetIds": [SET], "includeWrites": False})

    def test_supported_policy_saves_and_submits(self):
        status, body = self.call("/api/workspace", {"revision": 2, "workspace": workspace()})
        self.assertEqual(status, 200, body); self.assertEqual(self.counts(), (3, 0, 0))
        status, body = self.export(3, "ok")
        self.assertEqual(status, 200, body); self.assertEqual(body["preflightFindings"], []); self.assertEqual(self.counts(), (3, 1, 1))

    def test_unsupported_policy_zero_saves(self):
        for key, value in UNSUPPORTED:
            with self.subTest(key):
                w = workspace(); w["mappings"][0]["mappings"][0]["temporalPolicy"][key] = value
                status, body = self.call("/api/workspace", {"revision": 2, "workspace": w})
                self.assertEqual(status, 422, body); self.assertIn("mapping-set", body["error"])
                self.assertEqual(self.counts(), (2, 0, 0))

    def test_unsupported_policy_zero_submissions(self):
        for n, (key, value) in enumerate(UNSUPPORTED):
            with self.subTest(key):
                w = workspace(); w["mappings"][0]["mappings"][0]["temporalPolicy"][key] = value
                with closing(sqlite3.connect(self.db)) as c, c: c.execute("UPDATE workspace SET body=? WHERE id=1", (json.dumps(w),))
                status, body = self.export(2, f"refused-{n}")
                self.assertEqual(status, 422, body)
                self.assertIn("Unsupported temporal policy: mixer1-mapping/temp: temporalPolicy", body["error"])
                self.assertEqual(self.counts(), (2, 0, 0))

    def test_policy_problems_names_each_field(self):
        w = workspace(); p = w["mappings"][0]["mappings"][0]["temporalPolicy"]; p["uncertainInput"] = "accept"; p["maxAgeMs"] = 86400001
        problems = publication.policy_problems(w, [SET])
        self.assertEqual(len(problems), 2); self.assertTrue(problems[0].startswith("mixer1-mapping/temp: temporalPolicy.maxAgeMs: "))
        self.assertEqual(publication.policy_problems(w, [OTHER_SET]), [])
        self.assertEqual(publication.policy_problems(workspace(), [SET, OTHER_SET]), [])


if __name__ == "__main__":
    unittest.main()
