"""P4-F D4b: the conversion and adoption section of the interpretation screen (fixtures/solution-intake/adoption-screen-1/RULES.md).

The browser acceptance (scripts/adoption-screen/accept.py) drives the screen in an isolated container. These tests check,
without a browser, what that run relies on: the section calls only the routes RULES.md section 2 names, those routes are
the server's own, the chain's controls are unchanged, and the chain's JSON form carries every field the section reads.
"""
import json, re, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]

JS = (R/"frontend/interpretations.js").read_text(encoding="utf-8")
SECTION = JS[JS.index("/* P4-F D4b:"):]
RULES = (R/"fixtures/solution-intake/adoption-screen-1/RULES.md").read_text(encoding="utf-8")
WRITES = ["/api/interpretations-decision", "/api/interpretations-editor", "/api/interpretations-plan", "/api/interpretations-adopt"]


class Screen(unittest.TestCase):
    def test_the_section_calls_only_its_routes(self):
        called = set(re.findall(r"itApi\('(/api/[a-z-]+)'", SECTION)) | set(re.findall(r"itWrite\('(/api/[a-z-]+)'", SECTION))
        self.assertEqual(called, set(WRITES) | {"/api/interpretations-chain", "/api/interpretations", "/api/scenarios"})
        self.assertNotIn("fetch(", SECTION)  # every call goes through itApi (same origin, the editor header, escaped errors)
        for route in WRITES: self.assertIn(f"`PUT {route}`", RULES)

    def test_the_routes_are_the_servers(self):
        server = (R/"backend/server.py").read_text(encoding="utf-8")
        for route in WRITES + ["/api/interpretations-chain"]: self.assertIn(f'if self.path=="{route}"', server)
        self.assertIn('if self.path == "/api/scenarios":return self.reply(200,store.scenarios())', server)

    def test_adopt_only_a_whole_candidate(self):
        self.assertIn("p.status==='candidate'&&p.integrity==='ok'&&p.check==='ok'?'<button type=\"button\" data-it-adopt=", SECTION)
        self.assertIn("plan:{kind:p.kind,contractVersion:p.contractVersion,id:p.id,version:p.version,digest:p.digest}", SECTION)

    def test_the_chain_is_unchanged(self):
        chain = JS[JS.index("function itChainView()"):JS.index("function itChainFill()")]
        self.assertEqual(re.findall(r"\['(html|xlsx|json)'", chain), ["html", "xlsx", "json"])
        self.assertNotIn("it-act", chain)
        self.assertIn("insertAdjacentHTML('beforeend',itActView())", SECTION)

    def test_the_section_escapes_what_it_shows(self):
        for field in ("c.endpoint", "c.integrity", "c.check", "p.blockers.join", "g.id", "g.kind", "itAdopted.idempotencyKey"):
            self.assertRegex(SECTION, r"esc\(" + re.escape(field))


class ChainFields(unittest.TestCase):
    def test_the_json_form_has_what_the_section_reads(self):
        import base64, server, interpretation_chain as ch
        import generate_sidecar_4_plans as gp, test_p4f_sidecar4 as t4, test_p4f_sidecar4_plans as tp
        steps = gp.CHAIN + [gp.E(gp.CTX_C, "e4", gp.R1), gp.E(gp.REC_C, "e5", gp.R1 + 1), gp.E(gp.RUN_C, "e6", gp.R1 + 2),
                            gp.P("p1", gp.R1 + 3, "plans/count", gp.REC_C, gp.RUN_C), gp.P("p2", gp.R1 + 4, gp.A, gp.REC_A, gp.RUN_A)]
        tp.run_case({"steps": steps})
        r = ch.report(server.Store(tp.ROOT/"a"/"editor.sqlite3"), {"snapshotDigest": t4.snapshot_digest("g211"), "format": "json"})
        m = json.loads(r["content"])
        pin = {"kind", "contractVersion", "id", "version", "digest"}
        self.assertTrue(m["contracts"])
        for c in m["contracts"]:
            self.assertTrue({"contract", "endpoint", "integrity", "check", "runs", "plans"} <= set(c)); self.assertEqual(set(c["contract"]), pin)
            for run in c["runs"]: self.assertEqual(set(run["run"]), pin); self.assertIn("status", run)
            for p in c["plans"]:
                self.assertEqual(set(p["plan"]), pin); self.assertTrue({"status", "integrity", "check", "blockers"} <= set(p))
        self.assertEqual({p["status"] for c in m["contracts"] for p in c["plans"]}, {"candidate", "blocked"})


if __name__ == "__main__":
    unittest.main()
