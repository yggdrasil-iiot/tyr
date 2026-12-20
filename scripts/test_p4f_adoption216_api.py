"""P4-F D3a-2: adoption of one stored 2.16.0 candidate (fixtures/solution-intake/adoption-216-api/RULES.md).

Each case of cases.json runs on a fresh workspace database and its sidecar, written through the sidecar's own
functions, and is compared with oracle.json, which an independent reviewer wrote from the rules and fixtures alone.
"""
import copy, hashlib, json, sys, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server, publication as pub, interpretation_adoption as ia, interpretation_adoption_216 as ia216
import interpretation_sidecar as sc, sample_quality as sq
from test_p4f_evidence_builder import Sidecar, scenario, pin

F = R/"fixtures/solution-intake/adoption-216-api"
D1A = R/"fixtures/solution-intake/interpretation-evidence-2.29.0/valid"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = F/"oracle.json"
CONNECTION = {"id": "syn-g211-melsec", "label": "syn-g211-melsec (synthetic)", "equipmentInstanceId": "syn-g211-press2", "accessProfileRef": "melsec-device-v1"}
EMPTY = ("sources", "semantics", "targets", "graphs", "mappings")


def sha(b): return hashlib.sha256(b).hexdigest()


class Crash(Exception): pass


def _walk(doc, pointer):
    parts = pointer.split("/")[1:]; node = doc
    for p in parts[:-1]: node = node[int(p)] if isinstance(node, list) else node[p]
    return node, (int(parts[-1]) if isinstance(node, list) else parts[-1])


def pre_workspace(name, op, ch):
    """RULES.md section 5 step 2."""
    w = json.loads((D1A/f"{name}.workspace.json").read_text(encoding="utf-8"))
    for k in EMPTY: w[k] = []
    w["connections"] = [dict(CONNECTION)] if name == "g211-recipe-a" and op != "drop-connection" else []
    if op == "drop-equipment": w["equipment"] = []; w["connections"] = []
    if op == "present":
        d = json.loads((D1A/name/"wire/source-definition"/(ch["id"] + ".json")).read_bytes())
        d["evidenceRefs"] = [{"artifactId": "manual-" + d["id"], "locator": {"kind": "text-line", "line": 1}}]
        w["sources"].append({"definition": d, "label": d["id"], "note": "manual row", "origin": "synthetic", "capturedAt": "2026-12-20T00:00:00Z"})
    return w


def setup(name, op, ch, tmp):
    store = server.Store(Path(tmp)/"editor.sqlite3"); store.migrate(0, {})
    w = pre_workspace(name, op, ch)
    store.save(1, w)
    plan = None
    if op != "no-sidecar":
        _, carried, wire = scenario(name); side = Sidecar(store.path)
        plan = side.setup(name, carried, wire)
        if op == "blocked-plan":
            contract = json.loads(carried["contract"])
            plan = side.write(sc.plan, planId=f"synthetic/d1a/plan-{name}-no-run", subject=pin(contract), run=None)["document"]
    if plan is None:
        p = json.loads((D1A/name/"data/interp/interp-conversion-plan.json").read_bytes()); plan = {k: p[k] for k in ia216.PLAN_KEYS}
    state = store.read()
    request = {"idempotencyKey": f"d3a-{name}", "expectedRevision": state["revision"], "workspaceSha256": sq.digest(state["workspace"]), "plan": dict(plan)}
    return store, request


def call(store, value):
    try: return 200, "ok", ia216.adopt(store, value, server.check_state)
    except sc.Refused as e: return e.status, e.code, None


def run_case(case, tmp):
    name, ch = case["scenario"], case["change"]; op = ch["op"]
    store, request = setup(name, op, ch, tmp)
    if op == "stale-revision": request["expectedRevision"] = 1
    if op == "stale-sha": request["workspaceSha256"] = "0" * 64
    if op == "set": node, key = _walk(request, ch["pointer"]); node[key] = copy.deepcopy(ch["value"])
    if op == "crash-after-commit":
        def crash(point):
            if point == "after-commit": raise Crash()
        ia216._fault = crash
        try: call(store, request)
        except Crash: pass
        finally: ia216._fault = lambda point: None
    before = store.read()["revision"]
    status, code, result = call(store, request)
    if op in ("replay", "replay-other", "second-key", "receipt-removed", "export") and status == 200:
        state = store.read()
        if op == "replay-other": request = dict(request, workspaceSha256=sq.digest(state["workspace"]))
        if op == "second-key": request = dict(request, idempotencyKey="d3a-again", expectedRevision=state["revision"], workspaceSha256=sq.digest(state["workspace"]))
        if op == "receipt-removed": ia.receipt_path(store, request["idempotencyKey"]).unlink()
        if op == "export":
            mapping = next(g["id"] for g in result["record"]["generated"] if g["kind"] == "mapping-set")
            try:
                pub.export(store, {"revision": result["revision"], "id": "s1", "streamId": "line1", "proposedBy": "proposer", "mappingSetIds": [mapping],
                                   "includeWrites": False}, server.Conflict, server.build_package, pub.Adapter())
                return {"status": 200, "code": "ok"}
            except ValueError as e:
                return {"status": 422, "code": "export.until-d3b" if "not submitted before stage D3b" in str(e) else "unexpected: " + str(e)[:200]}
        before = store.read()["revision"]
        status, code, result = call(store, request)
    out = {"status": status, "code": code}
    if status != 200: return out
    state = store.read(); record = result["record"]
    with tempfile.TemporaryDirectory() as t:
        server.build_package(state["workspace"], Path(t)); p = json.loads((Path(t)/"proposal.json").read_text(encoding="utf-8"))
    have = {(f["kind"], f["id"]): f["sha256"] for f in p["files"]}
    receipt = ia.receipt_path(store, record["idempotencyKey"])
    out.update(revisionAfter=result["revision"], newRevision=state["revision"] != before,
               generated=[[g["kind"], g["id"]] for g in record["generated"]], citedArtifacts=record["citedArtifacts"],
               evidence=sorted(record["evidence"]), packageBytesEqual=all(have.get((g["kind"], g["id"])) == g["sha256"] for g in record["generated"]),
               receipt=receipt.is_file() and sha(receipt.read_bytes()) == result["receiptSha256"])
    return out


class OracleCases(unittest.TestCase):
    @unittest.skipUnless(ORACLE.is_file(), "oracle.json not written yet")
    def test_every_case_matches_the_oracle(self):
        expected = {x["case"]: {k: v for k, v in x.items() if k != "case"} for x in json.loads(ORACLE.read_text(encoding="utf-8"))["cases"]}
        self.assertEqual(sorted(expected), sorted(c["case"] for c in CASES))
        for case in CASES:
            with self.subTest(case["case"]), tempfile.TemporaryDirectory() as t:
                self.assertEqual(run_case(case, t), expected[case["case"]])


class Adoption(unittest.TestCase):
    def test_the_record_and_bytes(self):
        """The record holds what RULES.md section 2 says, the evidence bytes are stored with it, and the closure is the
        D1a bundle's wire set."""
        for name in ("g23-temp", "g211-recipe-a"):
            with self.subTest(name), tempfile.TemporaryDirectory() as t:
                store, request = setup(name, "none", {}, t)
                _, _, result = call(store, request); r = result["record"]
                bundle = sorted((json.loads(p.read_bytes())["kind"], json.loads(p.read_bytes())["id"], sha(p.read_bytes())) for p in (D1A/name/"wire").rglob("*.json"))
                self.assertEqual(sorted((g["kind"], g["id"], g["sha256"]) for g in r["generated"]), bundle)
                self.assertEqual(r["requestSha256"], ia216.request_sha256(request))
                other_plan = dict(request, plan=dict(request["plan"], version="0.0.0"))
                self.assertNotEqual(ia216.request_sha256(other_plan), r["requestSha256"])
                receipt = json.loads(ia.receipt_path(store, request["idempotencyKey"]).read_text(encoding="utf-8"))
                self.assertEqual((receipt["storage"], result["storage"]), ("workspace-commit", "workspace-commit"))
                self.assertEqual((r["before"], r["after"]), ({"revision": 2, "workspaceSha256": request["workspaceSha256"]}, {"revision": 3}))
                with store.connect() as c: row = ia.stored(c)[request["idempotencyKey"]]
                self.assertEqual({k: sha(v) for k, v in row["files"].items()}, r["evidence"])
                _, carried, _ = scenario(name)
                for role in ("snapshot", "bundle", "profile", "context", "contract", "run"): self.assertEqual(row["files"][role], carried[role])
                self.assertEqual([row["files"][f"decision-{i}"] for i in range(1, len(carried["decisions"]) + 1)], carried["decisions"])
                rows = {tuple(x) for x in json.loads(row["files"]["plan-wire"])}
                self.assertTrue({(g["kind"], g["id"], g["version"], g["sha256"]) for g in r["generated"]} <= rows)
                w = store.read()["workspace"]
                for s in w["sources"]: self.assertNotIn("importRef", s)
                self.assertEqual((w["sources"][0]["origin"], w["sources"][0]["capturedAt"]), ("synthetic", r["adoptedAt"]))
                self.assertEqual(w["sources"][0]["note"], f"Adopted by Tyr adoption {request['idempotencyKey']} from conversion plan {r['plan']['id']} "
                                 f"{r['plan']['version']}. This note is not a manual review; the definition keeps the evidence references it was adopted with.")

    def test_a_refusal_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            store, request = setup("g211-recipe-a", "drop-connection", {}, t)
            before = store.read(); status, code, _ = call(store, request)
            self.assertEqual((status, code), (422, "adoption.workspace-invalid"))
            self.assertEqual(store.read()["workspace"], before["workspace"]); self.assertEqual(store.read()["revision"], before["revision"])
            with store.connect() as c: self.assertEqual(ia.stored(c), {})
            self.assertFalse(ia.receipt_path(store, request["idempotencyKey"]).exists())

    def test_the_route(self):
        with tempfile.TemporaryDirectory() as t:
            store, request = setup("g23-temp", "none", {}, t)
            httpd = server.make_server(store, 0)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                url = f"http://127.0.0.1:{httpd.server_address[1]}/api/interpretations-adopt"
                def post(v):
                    req = urllib.request.Request(url, data=json.dumps(v).encode(), method="PUT", headers={"Content-Type": "application/json", "X-Tyr-Editor": "1"})
                    try:
                        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
                    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
                status, body = post(dict(request, expectedRevision=1))
                self.assertEqual((status, body["code"]), (409, "adoption.workspace-changed"))
                status, body = post(request)
                self.assertEqual((status, body["storage"], body["revision"]), (200, "workspace-commit", 3))
            finally:
                httpd.shutdown(); httpd.server_close()


class Refusals(unittest.TestCase):
    """The refusals of RULES.md section 3 the synthetic sidecar cannot reach: the stored wire documents are changed
    between the read and the adoption (by replacing interpretation_evidence.read for the call)."""
    def refuse(self, change, name="g23-temp", pre=None):
        import interpretation_evidence as ie
        real = ie.read
        def read(db, plan_pin):
            plan, carried, plan_wire, stored = real(db, plan_pin); stored = dict(stored); change(stored); return plan, carried, plan_wire, stored
        with tempfile.TemporaryDirectory() as t:
            store, request = setup(name, "none", {}, t)
            if pre: request = pre(store, request)
            ie.read = read
            try: status, code, _ = call(store, request)
            finally: ie.read = real
            return status, code

    @staticmethod
    def key(stored, kind, did): return next(k for k in stored if k[:2] == (kind, did))

    def edit(self, kind, did, f):
        def change(stored):
            k = self.key(stored, kind, did); d = json.loads(stored[k]); f(d); stored[k] = ia.text(d)
        return change

    def test_a_workspace_not_at_2_0_0(self):
        """Step 3: a workspace of another version (here the stored workspace read with workspaceVersion 1.0.0)."""
        real = ia._current
        def current(store):
            rev, state, rest = real(store); state = dict(state, workspaceVersion="1.0.0"); return rev, state, rest
        with tempfile.TemporaryDirectory() as t:
            store, request = setup("g23-temp", "none", {}, t)
            rev, state, _ = current(store)
            request = dict(request, expectedRevision=rev, workspaceSha256=sq.digest(state))
            ia._current = current
            try: status, code, _ = call(store, request)
            finally: ia._current = real
        self.assertEqual((status, code), (422, "adoption.workspace-version"))

    def test_a_reference_not_stored(self):
        self.assertEqual(self.refuse(lambda s: s.pop(self.key(s, "source-definition", "syn-l1-mode"))), (422, "adoption.closure"))

    def test_two_versions_of_one_document(self):
        def change(s):
            k = self.key(s, "mapping-set", "syn-pio-line1-mapping"); d = json.loads(s[k])
            d["mappings"][0]["valueRef"]["sourceRef"]["version"] = "2.0.0"; s[k] = ia.text(d)
            src = self.key(s, "source-definition", d["mappings"][0]["valueRef"]["sourceRef"]["id"]); e = json.loads(s[src]); e["version"] = "2.0.0"
            s[(src[0], src[1], "2.0.0")] = ia.text(e)
        self.assertEqual(self.refuse(change), (422, "adoption.closure"))

    def test_bytes_not_written_by_tyr(self):
        def change(s):
            k = self.key(s, "semantic-definition", "syn-pio-line1-model"); s[k] = json.dumps(json.loads(s[k])).encode()
        self.assertEqual(self.refuse(change), (422, "adoption.wire-bytes"))

    def test_a_reserved_artifact(self):
        def cite(d): d["evidenceRefs"][0]["artifactId"] = "manual-x"
        self.assertEqual(self.refuse(self.edit("target-instance", "syn-pio-line1", cite)), (422, "adoption.artifact-reserved"))

    def test_an_artifact_another_record_names(self):
        def pre(store, request):
            state = store.read(); w = state["workspace"]
            other = {"recordVersion": "2.0.0", "storage": "workspace-commit", "idempotencyKey": "other", "requestSha256": "b" * 64,
                     "adoptedAt": "2026-12-20T00:00:00Z", "plan": dict(request["plan"]), "evidence": {"plan": "c" * 64},
                     "generated": [{"kind": "mapping-set", "id": "elsewhere", "version": "1.0.0", "sha256": "d" * 64}],
                     "citedArtifacts": ["synthetic-pio-like-manual"], "before": {"revision": 2, "workspaceSha256": sq.digest(w)}, "after": {"revision": 3}}
            w[ia.SECTION] = [other]; store.save(2, w, adoption={"record": other, "files": {}})
            s = store.read(); return dict(request, expectedRevision=s["revision"], workspaceSha256=sq.digest(s["workspace"]))
        self.assertEqual(self.refuse(lambda s: None, pre=pre), (409, "adoption.artifact-shared"))

    def test_the_manifest_preflight(self):
        def label(d): d["label"] = "changed after the plan"
        self.assertEqual(self.refuse(self.edit("target-instance", "syn-pio-line1", label)), (422, "evidence.target"))

    def test_damaged_evidence_refuses_the_result(self):
        with tempfile.TemporaryDirectory() as t:
            store, request = setup("g23-temp", "none", {}, t); call(store, request)
            with store.connect() as c: c.execute(f"UPDATE {ia.EVIDENCE} SET body=? WHERE role='plan'", (b"x",))
            self.assertEqual(call(store, request)[:2], (409, "adoption.evidence-damaged"))


if __name__ == "__main__":
    unittest.main()
