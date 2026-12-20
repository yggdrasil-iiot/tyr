"""P4-F D1b: the 2.29.0 manifest builder, read-only from the interpretation sidecar.

Rules: fixtures/solution-intake/interpretation-evidence-builder/RULES.md. The expected results (oracle.json) were written
separately from the rules, the cases and the D1a bundles, without the code under test. Each sidecar case runs on a fresh
workspace database through the sidecar's own write functions; fixtures are synthetic.
"""
import base64, copy, hashlib, json, shutil, sys, tempfile, unittest
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server
import interpretation_intake as ii, interpretation_sidecar as sc, interpretation_evidence as ie
import p3a_contracts as p3a
from test_p4f_sidecar2 import tamper
from test_p4f_sidecar4 import flip

F = R/"fixtures/solution-intake"; B = F/"interpretation-evidence-builder"; V = F/"interpretation-evidence-2.29.0/valid"
CASES = json.loads((B/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = B/"oracle.json"
AT = "2026-12-19T00:00:00Z"
PIN = ("kind", "contractVersion", "id", "version", "digest")
WIRE = ("source-definition", "value-graph", "semantic-definition", "target-instance", "mapping-set")


def text(v): return (json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
def sha(b): return hashlib.sha256(b).hexdigest()
def b64(b): return base64.b64encode(b).decode()
def pin(d): return {k: d[k] for k in PIN}


def scenario(name):
    """The D1a valid bundle of `name`: its manifest, carried bytes by role, and wire bytes by key."""
    root = V/name; m = json.loads((root/"interpretation/0.json").read_text(encoding="utf-8"))
    data = lambda aid: (root/"data/interp"/(aid + ".json")).read_bytes()
    carried = {"snapshot": data("interp-snapshot"), "bundle": data("interp-bundle"), "profile": data("interp-profile"),
               "context": data("interp-semantic-context"), "decisions": [data(x["evidence"]["id"]) for x in m["editor"]["decisions"]],
               "contract": data("interp-generation-contract"), "run": data("interp-virtual-run"), "plan": data("interp-conversion-plan")}
    proposal = json.loads((root/"proposal.json").read_text(encoding="utf-8"))
    wire = {(e["kind"], e["id"], e["version"]): (root/e["path"]).read_bytes() for e in proposal["files"] if e["kind"] in WIRE}
    return m, carried, wire


def _walk(doc, pointer):
    parts = pointer.split("/")[1:]; node = doc
    for p in parts[:-1]: node = node[int(p)] if isinstance(node, list) else node[p]
    return node, (int(parts[-1]) if isinstance(node, list) else parts[-1])


def differs(a, b, at=""):
    """JSON pointers where a and b differ (a list of a different length differs as a whole)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [p for k in sorted(set(a) | set(b)) for p in (differs(a.get(k), b.get(k), f"{at}/{k}") if k in a and k in b else [f"{at}/{k}"])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [p for i, (x, y) in enumerate(zip(a, b)) for p in differs(x, y, f"{at}/{i}")]
    return [] if a == b and type(a) is type(b) else [at]


class Sidecar:
    """A fresh workspace database and its sidecar, written through the sidecar's own functions."""
    def __init__(self, db):
        self.db = db; self.store = server.Store(db); self.n = 0

    def write(self, fn, **value):
        st = sc.status(self.db); self.n += 1
        return fn(self.store, dict(sidecarId=st["sidecarId"], expectedRevision=st["revision"], idempotencyKey=f"k{self.n}", **value))

    def setup(self, name, carried, wire):
        sc.start(self.store, {})
        self.write(sc.import_set, files={r: b64(carried[r]) for r in ("snapshot", "bundle", "profile")})
        digest = json.loads(carried["snapshot"])["digest"]
        for d in carried["decisions"]: self.write(sc.decision, snapshotDigest=digest, document=b64(d))
        self.write(sc.editor_document, document=b64(carried["context"]), wire=[b64(x) for x in wire.values()])
        for role in ("contract", "run"): self.write(sc.editor_document, document=b64(carried[role]), wire=[])
        contract, run = (json.loads(carried[r]) for r in ("contract", "run"))
        return self.write(sc.plan, planId=f"synthetic/d1a/plan-{name}", subject=pin(contract), run=pin(run))["document"]


def repin(doc, wire):
    c = copy.deepcopy(doc); a = c["body"]["assembly"]
    pins = [a[k] for k in ("sourceDefinition", "semanticDefinition", "targetInstance", "mappingSet") if k in a] + a.get("sources", []) + a.get("graphs", [])
    for p in pins: p["sha256"] = sha(wire[(p["kind"], p["id"], p["version"])])
    c.pop("digest"); c["digest"] = ii.digest(c); return c


def outcome(m, built):
    d = differs(m, built)
    return {"result": "ok", "manifestEqualsD1a": not d, **({"manifestDiffers": d} if d else {})}


def run_case(case, tmp):
    """The result of one case of cases.json (RULES.md section 5)."""
    m, carried, wire = scenario(case["scenario"]); ch = case.get("change") or {}
    adoption = copy.deepcopy(m["adoption"])
    try:
        if ch.get("op") == "assemble":
            doc = json.loads(carried[ch["role"]]); node, key = _walk(doc, ch["pointer"]); node[key] = copy.deepcopy(ch["value"])
            carried[ch["role"]] = text(doc)
            _, _, built = ie.assemble(carried, {k: sha(v) for k, v in wire.items()}, wire, adoption, AT)
            return outcome(m, built)
        db = Path(tmp)/"editor.sqlite3"; side = Sidecar(db)
        plan = None if ch.get("op") == "skip-start" else side.setup(case["scenario"], carried, wire)
        if plan is None: plan = {"kind": "conversion-plan", "contractVersion": "2.16.0", "id": "x", "version": "1.0.0", "digest": "0" * 64}
        contract = json.loads(carried["contract"])
        if ch.get("op") == "plan-blocked":
            plan = side.write(sc.plan, planId="synthetic/d1b/blocked", subject=pin(contract), run=None)["document"]
        elif ch.get("op") == "contract":
            side.write(sc.editor_document, document=b64((F/ch["context"]).read_bytes()), wire=[])
            other = repin(json.loads((F/ch["file"]).read_text(encoding="utf-8")), wire)
            side.write(sc.editor_document, document=b64(text(other)), wire=[])
            plan = side.write(sc.plan, planId="synthetic/d1b/other", subject=pin(other), run=None)["document"]
        elif ch.get("op") == "tamper":
            p = sc.path(db)
            if ch["what"] == "wire": flip(p, "wire_documents", "sha256", "kind, id, version", ch["index"])
            else: tamper(p, "SELECT document_sha256 FROM editor_documents WHERE kind='conversion-plan' AND id=?", (plan["id"],))
        elif ch.get("op") == "wire-drop": wire.pop(tuple(ch["key"]))
        elif ch.get("op") == "wire-append": wire[tuple(ch["key"])] += b"\n"
        for c in [ch] if ch.get("op") in ("set", "remove") else case.get("changes", []):
            target = plan if c["in"] == "plan" else adoption
            if c["op"] == "set": target[c["member"]] = copy.deepcopy(c["value"])
            else: target.pop(c["member"])
        _, _, built = ie.from_sidecar(db, plan, adoption, wire, AT)
        return outcome(m, built)
    except sc.Refused as e:
        return {"result": e.code}


class OracleCases(unittest.TestCase):
    @unittest.skipUnless(ORACLE.is_file(), "oracle.json not written yet")
    def test_every_case_matches_the_oracle(self):
        expected = {c["case"]: c for c in json.loads(ORACLE.read_text(encoding="utf-8"))["cases"]}
        self.assertEqual(sorted(expected), sorted(c["case"] for c in CASES))
        for case in CASES:
            with self.subTest(case=case["case"]), tempfile.TemporaryDirectory() as tmp:
                want = {k: v for k, v in expected[case["case"]].items() if k != "case"}
                self.assertEqual(run_case(case, tmp), want)


class Builder(unittest.TestCase):
    def build(self, name, tmp):
        m, carried, wire = scenario(name); db = Path(tmp)/"editor.sqlite3"
        plan = Sidecar(db).setup(name, carried, wire)
        return m, carried, wire, db, plan

    def test_read_only(self):
        # The sidecar and the workspace database are byte for byte what they were, and the revision is unchanged.
        with tempfile.TemporaryDirectory() as tmp:
            m, _, wire, db, plan = self.build("g23-temp", tmp)
            before = (sc.path(db).read_bytes(), db.read_bytes(), sc.status(db)["revision"])
            ie.from_sidecar(db, plan, m["adoption"], wire, AT)
            with self.assertRaises(sc.Refused): ie.from_sidecar(db, dict(plan, digest="0" * 64), m["adoption"], wire, AT)
            self.assertEqual((sc.path(db).read_bytes(), db.read_bytes(), sc.status(db)["revision"]), before)

    def test_built_bundle_passes_tyr_preflight(self):
        # The D1a bundle with its interpretation part replaced by what the builder wrote from the sidecar.
        for name in ("g23-temp", "g211-recipe-a"):
            with self.subTest(scenario=name), tempfile.TemporaryDirectory() as tmp:
                m, _, wire, db, plan = self.build(name, tmp)
                files, entries, built = ie.from_sidecar(db, plan, m["adoption"], wire, AT)
                root = Path(tmp)/"bundle"; shutil.copytree(V/name, root)
                proposal = json.loads((root/"proposal.json").read_text(encoding="utf-8"))
                for path, data in files: (root/path).write_bytes(data)
                ours = {e["path"] for e in entries}
                proposal["files"] = sorted([e for e in proposal["files"] if e["path"] not in ours] + entries, key=lambda e: e["path"])
                (root/"proposal.json").write_bytes(text(proposal))
                errors, _ = p3a.validate_package(root)
                self.assertEqual(errors, [])
                self.assertEqual(built["editor"]["conversionPlan"]["sha256"], sha(ii.jcs(json.loads(dict(files)["data/interp/interp-conversion-plan.json"])).encode("utf-8")))

    def test_d1a_generator_uses_the_builder(self):
        # assemble on the D1a documents gives the D1a manifest and files byte for byte.
        for name in ("g23-temp", "g211-recipe-a"):
            m, carried, wire = scenario(name)
            files, entries, built = ie.assemble(carried, {k: sha(v) for k, v in wire.items()}, wire, m["adoption"], AT)
            with self.subTest(scenario=name):
                for path, data in files: self.assertEqual(data, (V/name/path).read_bytes(), path)
                self.assertEqual([e["path"] for e in entries][-1], ie.MANIFEST_PATH)


if __name__ == "__main__":
    unittest.main()
