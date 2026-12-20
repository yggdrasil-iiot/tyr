"""P4-F D3a-1: workspace records of adopted 2.16.0 candidates (fixtures/solution-intake/adoption-216/RULES.md).

Each case of cases.json runs on a fresh workspace store and is compared with oracle.json, which an independent
reviewer wrote from the rules and fixtures alone.
"""
import copy, hashlib, json, re, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import server, publication as pub, interpretation_adoption as ia, interpretation_adoption_216 as ia216, sample_quality as sq

F = R/"fixtures/solution-intake/adoption-216"
D1A = R/"fixtures/solution-intake/interpretation-evidence-2.29.0/valid"
CASES = json.loads((F/"cases.json").read_text(encoding="utf-8"))["cases"]
ORACLE = F/"oracle.json"
CONNECTION = {"id": "syn-g211-melsec", "label": "syn-g211-melsec (synthetic)", "equipmentInstanceId": "syn-g211-press2", "accessProfileRef": "melsec-device-v1"}
CODES = (("manual evidence reference mismatch", "workspace.manual-evidence"), ("missing logical connection", "workspace.connection"),
         ("missing equipment", "workspace.equipment"), ("non-PLC context mismatch", "workspace.equipment"),
         ("cites an artifact its record does not name", "record.artifact-unnamed"), ("two records name one artifact", "record.artifact-shared"),
         ("interpretationAdoptions: invalid record", "record.invalid"), ("interpretationAdoptions: expected list", "record.invalid"),
         ("adoption records are immutable", "record.append"), ("an adoption appends exactly its own record", "record.append"),
         ("Adoption evidence missing or stale", "export.evidence-missing"))


def sha(b): return hashlib.sha256(b).hexdigest()


def code(e):
    text = str(e)
    for needle, c in CODES:
        if needle in text: return c
    return "unexpected: " + text[:200]


def cited(doc): return ia216._cited(doc)


def standard(scenario, revision1_sha):
    """The scenario's workspace and the standard record (RULES.md section 6)."""
    w = json.loads((D1A/f"{scenario}.workspace.json").read_text(encoding="utf-8"))
    if scenario == "g211-recipe-a": w["connections"] = [dict(CONNECTION)]
    plan_raw = (D1A/scenario/"data/interp/interp-conversion-plan.json").read_bytes(); plan = json.loads(plan_raw)
    gen, arts = [], set()
    for p in (D1A/scenario/"wire").rglob("*.json"):
        raw = p.read_bytes(); d = json.loads(raw)
        gen.append({"kind": d["kind"], "id": d["id"], "version": d["version"], "sha256": sha(raw)}); arts |= cited(d)
    gen.sort(key=lambda g: (ia216.KINDS.index(g["kind"]), g["id"]))
    record = {"recordVersion": "2.0.0", "storage": "workspace-commit", "idempotencyKey": f"d3a-{scenario}", "requestSha256": "a" * 64,
              "adoptedAt": "2026-12-20T00:00:00Z", "plan": {k: plan[k] for k in ia216.PLAN_KEYS}, "evidence": {"plan": sha(plan_raw)},
              "generated": gen, "citedArtifacts": sorted(arts), "before": {"revision": 1, "workspaceSha256": revision1_sha}, "after": {"revision": 2}}
    return w, record


def _walk(doc, pointer):
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.split("/")[1:]]
    node = doc
    for p in parts[:-1]: node = node[int(p)] if isinstance(node, list) else node[p]
    return node, (int(parts[-1]) if isinstance(node, list) else parts[-1])


def package(state):
    with tempfile.TemporaryDirectory() as t:
        server.build_package(state, Path(t)); p = json.loads((Path(t)/"proposal.json").read_text(encoding="utf-8"))
        return {(f["kind"], f["id"]): f["sha256"] for f in p["files"]}, Path(t)


def run_case(case, tmp):
    ch = case["change"]; op = ch["op"]
    store = server.Store(Path(tmp)/"editor.sqlite3"); store.migrate(0, {})
    w, record = standard(case["scenario"], sq.digest(store.read()["workspace"]))
    if op == "drop-connection": w["connections"] = []
    if op == "drop-equipment": w["equipment"] = []
    if op == "record-set":
        for pointer, value in [[ch["pointer"], ch["value"]]] + ch.get("also", []): node, key = _walk(record, pointer); node[key] = copy.deepcopy(value)
    if op == "record-remove-generated": record["generated"] = [g for g in record["generated"] if (g["kind"], g["id"]) != (ch["kind"], ch["id"])]
    if op == "source-cite":
        d = next(r["definition"] for r in w["sources"] if r["definition"]["id"] == ch["id"]); d["evidenceRefs"][0]["artifactId"] = ch["artifactId"]
    try:
        if op == "drop-record": store.save(1, w)
        else:
            w[ia.SECTION] = [record]
            if op == "normal-save-adds-record": store.save(1, w)
            else: store.save(1, w, adoption={"record": record, "files": {}})
        if op == "second-record":
            second = dict(copy.deepcopy(record), **copy.deepcopy(ch["members"]))
            second.update(before={"revision": 2, "workspaceSha256": sq.digest(store.read()["workspace"])}, after={"revision": 3})
            w2 = store.read()["workspace"]; w2[ia.SECTION] = w2[ia.SECTION] + [second]
            store.save(2, w2, adoption={"record": second, "files": {}})
        if op == "export":
            mapping = next(g["id"] for g in record["generated"] if g["kind"] == "mapping-set")
            pub.export(store, {"revision": 2, "id": "s1", "streamId": "line1", "proposedBy": "proposer", "mappingSetIds": [mapping], "includeWrites": False},
                       server.Conflict, server.build_package, pub.Adapter())
            return {"result": "ok"}
    except (ValueError, server.Invalid) as e:
        return {"result": code(e)}
    if op in ("second-record",): return {"result": "ok"}
    state = store.read()["workspace"]
    with tempfile.TemporaryDirectory() as t:
        server.build_package(state, Path(t)); p = json.loads((Path(t)/"proposal.json").read_text(encoding="utf-8"))
    have = {(f["kind"], f["id"]): f["sha256"] for f in p["files"]}
    return {"result": "ok", "packageBytesEqual": all(have.get((g["kind"], g["id"])) == g["sha256"] for g in record["generated"]),
            "notes": sorted(f["id"] for f in p["files"] if f["kind"] == "evidence-artifact" and f["id"] in record["citedArtifacts"])}


class OracleCases(unittest.TestCase):
    @unittest.skipUnless(ORACLE.is_file(), "oracle.json not written yet")
    def test_every_case_matches_the_oracle(self):
        expected = {x["case"]: {k: v for k, v in x.items() if k != "case"} for x in json.loads(ORACLE.read_text(encoding="utf-8"))["cases"]}
        self.assertEqual(sorted(expected), sorted(c["case"] for c in CASES))
        for case in CASES:
            with self.subTest(case["case"]), tempfile.TemporaryDirectory() as t:
                self.assertEqual(run_case(case, t), expected[case["case"]])


class Package(unittest.TestCase):
    def test_note_text_and_artifact(self):
        with tempfile.TemporaryDirectory() as t:
            store = server.Store(Path(t)/"editor.sqlite3"); store.migrate(0, {})
            w, record = standard("g23-temp", sq.digest(store.read()["workspace"])); w[ia.SECTION] = [record]
            store.save(1, w, adoption={"record": record, "files": {}})
            folder = Path(t)/"pkg"; server.build_package(store.read()["workspace"], folder)
            note = (folder/"data/notes/synthetic-pio-like-manual.txt").read_bytes()
            self.assertEqual(note, ("Adopted by Tyr adoption d3a-g23-temp from conversion plan " + record["plan"]["id"] + " " + record["plan"]["version"]
                                    + " (digest " + record["plan"]["digest"] + ").\nThe adopted documents cite this note. Tyr wrote it at adoption from the "
                                    "adoption record; it is not a manual review and it is no product evidence.\n").encode("utf-8"))
            art = json.loads((folder/"evidence/synthetic-pio-like-manual.json").read_text(encoding="utf-8"))
            self.assertEqual(art, {"kind": "evidence-artifact", "schemaVersion": "1.1.0", "id": "synthetic-pio-like-manual", "version": "1.0.0",
                                   "origin": "synthetic", "file": {"path": "data/notes/synthetic-pio-like-manual.txt", "sha256": sha(note), "mediaType": "text/plain"},
                                   "capturedAt": "2026-12-20T00:00:00Z", "product": None, "scope": ["syn-pio-line1"]})

    def test_adopted_row_is_not_an_import(self):
        # An adopted row keeps the editor's row shape: it never carries importRef (RULES.md section 1).
        with tempfile.TemporaryDirectory() as t:
            store = server.Store(Path(t)/"editor.sqlite3"); store.migrate(0, {})
            w, record = standard("g23-temp", sq.digest(store.read()["workspace"])); w[ia.SECTION] = [record]
            w["sources"][0]["importRef"] = {"batchId": "b", "observationId": "o"}
            with self.assertRaises((ValueError, server.Invalid)): store.save(1, w, adoption={"record": record, "files": {}})


if __name__ == "__main__":
    unittest.main()
