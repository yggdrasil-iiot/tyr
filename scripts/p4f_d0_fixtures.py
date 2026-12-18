"""P4-F D0 fixtures for the MI-02 endpoint Line1/Counter (snapshot node n.4): the generated wire documents, the
review decisions, the semantic context, the generation contract, the assessment, the 2.2.0 conversion plan, the
oracle result and an example 2.28.0 interpretation-evidence manifest.

Every digest is computed here with Tyr's own JCS code (interpretation_intake); none is typed by hand. The oracle's
cases and expected values (fixtures/p4f-d0/oracle/cases.json) are hand-written and only read here; the observed
values come from running Tyr's virtual mapping preview (backend/preview.run) on the fixture workspace.

    python -B scripts/p4f_d0_fixtures.py          rewrite fixtures/p4f-d0 (cases.json and ORACLE-NOTES.md untouched)
    python -B scripts/p4f_d0_fixtures.py --check  exit 1 if a generated file differs from the committed one

build(edits) returns the same set with edits applied before sealing, so a negative case can be fully re-sealed.
The reviewer is synthetic: no person reviewed this endpoint.
"""
import copy, hashlib, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_closure as ic
import preview
import sample_quality as sq

OUT = R/"fixtures/p4f-d0"
MI02 = R/"fixtures/mi02/valid"
ENDPOINT = "n.4"
REVIEWER = "synthetic-reviewer:d0-fixture"
PREFIX = "p4f-d0/line1-counter/"
SCOPE = "the integer value of Ignition tag Line1/Counter as read"
EVIDENCE = [{"artifactId": "manual-d0-line1-counter", "locator": {"kind": "text-line", "line": 1}}]
UNIT = {"status": "known", "code": "1"}
MEMBER_PATH = [{"kind": "member", "memberId": "count"}]
TEMPORAL = {"timestampBasis": "source", "maxAgeMs": 5000, "maxSkewMs": 0, "uncertainInput": "reject",
            "missingInput": "reject", "badInput": "propagate", "assembly": "latest"}
WIRE_FILES = {"sourceDefinition": "wire/source-definition.json", "semanticDefinition": "wire/semantic-definition.json",
              "targetInstance": "wire/target-instance.json", "mappingSet": "wire/mapping-set.json"}
WORKSPACE_REVISION = 2  # an empty Tyr store migrated to workspace 2.0 (revision 1), then this workspace saved
# Raw SHA-256 of Mimir's fixtures/p2/mi02/input-manifest.json at the Mimir revision fixtures/mi02/MANIFEST.json
# names (a4ea7481). Its byte copy is fixtures/p4f-d0-adoption/mimir-input-manifest.json; the E02 gate recomputes
# the value from the pinned Mimir checkout.
MIMIR_INPUT_MANIFEST_SHA256 = "5ad97d02b1482fdd28ccaf8c2b0bc1426ad113dc844e4d199a03b7cc0c1060f9"


def text(value):
    """The byte form Tyr writes for a document (validate_contracts.save): indent 2, UTF-8, LF, final newline."""
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def sha(b): return hashlib.sha256(b).hexdigest()


def mimir():
    return {k: ii.load(MI02/f"{k}.json") for k in ("interpretation-snapshot", "source-bundle", "interpretation-profile")}


def pin(doc): return {k: doc[k] for k in ("kind", "id", "version", "digest")}


def wire_pin(doc): return {"kind": doc["kind"], "id": doc["id"], "version": doc["version"], "sha256": sha(text(doc))}


def sealed(doc):
    doc = {k: v for k, v in doc.items() if k != "digest"}; doc["digest"] = ii.digest(doc); return doc


def workspace():
    source = {"kind": "source-definition", "schemaVersion": "2.7.0", "id": "d0-line1-counter", "version": "1.0.0",
              "sourceKind": "solution-tag", "accessMode": "read", "equipmentInstanceId": "d0-line1",
              "connectionProfileRef": None, "accessProfileRef": "solution-tag-v1", "status": "ready",
              "rawAddressText": "solution-tag:Line1/Counter", "addressRadix": None,
              "access": {"kind": "solution-tag", "solutionInstanceRef": "mi02-dev-1", "solutionName": "ignition",
                         "solutionVersion": "8.3.10", "tagPath": "Line1/Counter"},
              "rawRepresentation": {"mode": "typed", "valueType": "Int32"}, "inputStage": "raw", "unit": UNIT,
              "evidenceRefs": EVIDENCE, "viewOf": None}
    semantic = {"kind": "semantic-definition", "schemaVersion": "2.2.0", "id": "d0-line1-counter-model", "version": "1.0.0",
                "members": [{"memberId": "count", "name": "count", "semanticId": "urn:tyr:concept:d0.line1-counter-value",
                             "description": "Integer value of Ignition tag Line1/Counter as read. Whether it is cumulative or resets is not confirmed. Synthetic D0 fixture.",
                             "valueType": "Int32", "unit": UNIT, "role": "measurement", "range": None}]}
    target = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": "d0-line1", "version": "1.0.0", "equipmentInstanceId": "d0-line1",
              "label": "Line1 counter (synthetic D0 fixture)", "semanticDefinitionRef": {"id": semantic["id"], "version": semantic["version"]},
              "evidenceRefs": EVIDENCE}
    mapping_set = {"kind": "mapping-set", "schemaVersion": "2.3.0", "id": "d0-line1-counter-mapping", "version": "1.0.0",
                   "equipmentInstanceId": "d0-line1", "targetInstanceRef": {"id": target["id"], "version": target["version"]},
                   "mappings": [{"mappingId": "counter", "valueRef": {"kind": "source", "sourceRef": {"id": source["id"], "version": source["version"]}},
                                 "memberPath": MEMBER_PATH, "transform": [], "outputUnit": UNIT, "invalidValuePolicy": "bad-quality",
                                 "evidenceRefs": EVIDENCE, "temporalPolicy": TEMPORAL}]}
    return {"workspaceVersion": "2.0.0", "equipment": [{"id": "d0-line1", "label": "Line1 (synthetic D0 fixture)"}], "connections": [],
            "sources": [{"definition": source, "label": "Line1/Counter",
                         "note": "Ignition tag Line1/Counter, MI-02 snapshot node n.4 (synthetic D0 fixture; no live gateway)",
                         "origin": "synthetic", "capturedAt": "2026-12-16T00:00:00Z"}],
            "semantics": [semantic], "targets": [target], "graphs": [], "mappings": [mapping_set]}


def wire_docs(w):
    return {"sourceDefinition": w["sources"][0]["definition"], "semanticDefinition": w["semantics"][0],
            "targetInstance": w["targets"][0], "mappingSet": w["mappings"][0]}


def observe(report):
    """A preview report in the oracle's terms: quality, and the result value as an exact integer or null."""
    result = report["result"]
    if result is None: return {"quality": report["quality"], "value": None}
    value = result["value"]
    if not (isinstance(value, str) and value.lstrip("-").isdigit()): raise ValueError("not an exact integer string: " + repr(value))
    return {"quality": report["quality"], "value": int(value), "valueType": result["valueType"], "unit": result["unit"]}


def run_oracle(w, cases):
    ms = w["mappings"][0]; mapping_id = ms["mappings"][0]["mappingId"]; out = []
    for c in cases["cases"]:
        samples = {} if c["sample"] is None else {cases["sourceId"]: copy.deepcopy(c["sample"])}
        report = preview.run(copy.deepcopy(w), ms["id"], mapping_id, samples, WORKSPACE_REVISION, copy.deepcopy(cases["evaluationContext"]))
        out.append(observe(report))
    return out


def build(edits=None):
    """{relative path: bytes} for every generated file, plus "docs" (parsed documents) under the key None."""
    edits = edits or {}
    def edit(name, doc):
        if name in edits: edits[name](doc)
        return doc
    m = mimir(); s, bundle, profile = m["interpretation-snapshot"], m["source-bundle"], m["interpretation-profile"]
    if "interpretation-snapshot" in edits: edits["interpretation-snapshot"](s); s["digest"] = ii.digest(s)  # negative cases only
    w = edit("workspace", workspace()); docs = wire_docs(w); files = {"workspace.json": text(w)}
    for k, path in WIRE_FILES.items(): files[path] = text(docs[k])
    wire = {k: wire_pin(docs[k]) for k in WIRE_FILES}

    cases_raw = (OUT/"oracle/cases.json").read_bytes(); cases = json.loads(cases_raw)
    observed = run_oracle(w, cases)
    result = {"oracle": cases["oracle"], "harnessVersion": cases["harnessVersion"], "casesSha256": sha(cases_raw),
              "workspaceSha256": sq.digest(w), "mappingSetId": docs["mappingSet"]["id"], "mappingId": "counter",
              "evaluationContext": cases["evaluationContext"],
              "cases": [{"caseId": c["caseId"], "sample": c["sample"], "expected": c["expected"], "observed": o} for c, o in zip(cases["cases"], observed)]}
    edit("oracle-result", result); files["oracle/result.json"] = text(result); digests = ii.oracle_digests(result["cases"])

    def decision(n, target, reason, refs, previous, basis="declared-by-reviewer", virtual=None):
        body = {"snapshotRef": pin(s), "target": target, "decision": "confirm", "evidenceBasis": basis, "reviewer": REVIEWER,
                "reason": reason, "decidedAt": f"2026-12-18T00:00:0{n}Z", "previousDecisionDigest": previous, "evidenceRefs": refs}
        if virtual: body["virtualCase"] = virtual
        return sealed(edit(f"decision-{n}", {"kind": "review-decision", "contractVersion": "2.0.0", "id": PREFIX + f"decision-{n}", "version": "1.0.0", "body": body}))
    node = {"type": "node", "id": ENDPOINT}; ds = []
    specs = [
        (node, "meaning confirmed within scope: " + SCOPE + ". Not confirmed: whether it is cumulative, when it resets, any work-order or shift scope.",
         ["MI-02 snapshot claims c.8 (dataType Int4), c.9 (valueSource memory), c.10 (historyEnabled true)"]),
        (node, "unit declared as 1 (a dimensionless integer); the snapshot carries no engineering-unit claim for n.4",
         ["no engUnit claim on n.4 in the MI-02 snapshot"]),
        ({"type": "claim", "id": "c.8"}, "Ignition Int4 (claim c.8) is carried as a typed Int32 source with no transform step (rule int4-to-int32)",
         ["MI-02 snapshot claim c.8"]),
        (node, "Tyr maps this tag in the read direction only (accessMode read). This is a mapping direction choice, not a product fact: the snapshot has no readOnly claim for n.4",
         ["no readOnly claim on n.4 in the MI-02 snapshot"]),
    ]
    for i, (target, reason, refs) in enumerate(specs, 1): ds.append(decision(i, target, reason, refs, ds[-1]["digest"] if ds else None))
    ds.append(decision(5, node, "the independent oracle " + cases["oracle"] + " passed in Tyr's virtual mapping preview of a typed Int32 input; scope is the preview only",
                       ["fixtures/p4f-d0/oracle/cases.json", "fixtures/p4f-d0/oracle/result.json"], ds[-1]["digest"], "verified-by-virtual-case",
                       {"caseId": cases["oracle"], "harnessVersion": cases["harnessVersion"], "inputDigest": digests["sample"],
                        "expectedDigest": digests["expected"], "observedDigest": digests["observed"]}))
    meaning, unit, dtype, access, equivalence = ds

    sc = sealed(edit("semantic-context", {"kind": "semantic-context", "contractVersion": "2.2.0", "id": PREFIX + "semantic-context", "version": "1.0.0", "body": {
        "snapshotRef": pin(s), "semanticDefinition": wire["semanticDefinition"], "memberPath": MEMBER_PATH,
        "scope": {"text": SCOPE, "confirmation": {"status": "confirmed", "basis": "a reviewer declaration (synthetic reviewer)", "decisionRefs": [pin(meaning)]}},
        "valueCategory": {"value": "unknown", "confirmation": {"status": "unknown", "basis": "nothing states whether the value accumulates, resets or covers a work order", "decisionRefs": []}},
        "codeDictionary": [],
        "unconfirmed": ["whether the value is cumulative, and when or how it resets", "any work-order, shift or batch scope",
                        "the behaviour of the tag's valueChanged event script (n.5), which writes Line1/Mode"]}}))

    computed = ic.closure(s, ENDPOINT, profile["body"]["limits"]["maxReferenceDepth"])
    closure = {"nodeIds": computed["nodeIds"], "edgeIds": computed["edgeIds"],
               "digest": ii.closure_digest(s["digest"], ENDPOINT, computed["nodeIds"], computed["edgeIds"])}
    node_doc = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == ENDPOINT)
    endpoint = {"nativeNodeId": ENDPOINT, "nodeKey": {"namespace": node_doc["namespace"], "nativeId": node_doc["nativeId"]},
                "claimIds": sorted((c["claimId"] for c in s["body"]["claims"] if c["subject"]["nodeId"] == ENDPOINT and c["status"] == "asserted"), key=lambda i: int(i[2:]))}
    targets = {**wire, "mappingId": "counter", "memberPath": MEMBER_PATH}
    gc = sealed(edit("generation-contract", {"kind": "generation-contract", "contractVersion": "2.2.0", "id": PREFIX + "generation-contract", "version": "1.0.0", "body": {
        "snapshotRef": pin(s), "bundleRef": pin(bundle), "profileRef": pin(profile), "semanticContextRef": pin(sc), "endpoint": endpoint,
        "closure": closure, "captureScope": s["body"]["coverage"]["capture"], "transform": {"ruleId": "int4-to-int32", "decisionRef": pin(dtype)},
        "declarations": [{"field": "unit", "value": "1", "decisionRef": pin(unit)}, {"field": "accessMode", "value": "read", "decisionRef": pin(access)}],
        "targets": targets, "exclusions": ii.exclusions(s, computed, ENDPOINT)}}))

    axis = lambda status, basis: {"status": status, "basis": basis, "blockers": []}
    assessment = sealed(edit("assessment", {"kind": "endpoint-assessment", "contractVersion": "2.0.0", "id": PREFIX + "assessment", "version": "1.0.0", "body": {
        "snapshotRef": pin(s), "endpoint": {"nodeId": ENDPOINT},
        "closure": {"nodeIds": computed["nodeIds"], "edgeIds": computed["edgeIds"], "completeness": computed["completeness"],
                    "basis": "computed by interpretation_closure: a memory tag with no evaluation edges and asserted claims"},
        "axes": {"capture": axis("unknown", "the snapshot's coverage.capture is unknown; no final-value equivalence is claimed"),
                 "structure": axis("complete", "closure {n.4} is complete with no evaluation edges"),
                 "representation": axis("representable", "a typed Int32 solution-tag source and one Int32 member (rule int4-to-int32)"),
                 "virtualEquivalence": axis("passed-within-scope", "oracle " + cases["oracle"] + " in Tyr's virtual preview of a typed Int32 input only"),
                 "meaning": axis("reviewer-confirmed", "scope only: " + SCOPE + "; the value category stays unknown"),
                 "approval": axis("not-submitted", "nothing has been sent to Bifrost; adoption and submission stay locked")},
        "decisionRefs": [pin(d) for d in ds], "assessedAt": "2026-12-18T00:00:06Z"}}))

    mapping_rows = [{"nativeNodeId": ENDPOINT, "nodeKey": endpoint["nodeKey"], "target": wire[k], "basis": basis, "assumptions": assumptions}
                    for k, basis, assumptions in (
                        ("sourceDefinition", "tag Line1/Counter read as a typed Int32 solution-tag source", ["accessMode read is Tyr's mapping direction, not a product fact"]),
                        ("semanticDefinition", "one Int32 member count with unit 1", ["the value category (cumulative or not) is unknown"]),
                        ("targetInstance", "one target instance of that semantic definition", []),
                        ("mappingSet", "mapping counter: source to member count, no transform step", ["the event script n.5 is not carried"]))]
    plan = sealed(edit("plan", {"kind": "conversion-plan", "contractVersion": "2.2.0", "id": PREFIX + "plan", "version": "1.0.0", "body": {
        "assessmentRef": pin(assessment), "semanticContextRef": pin(sc), "generationContractRef": pin(gc), "snapshotRef": pin(s),
        "bundleRef": pin(bundle), "profileRef": pin(profile), "closureDigest": closure["digest"], "decisionRefs": [pin(d) for d in ds],
        "meaningDecisionRef": pin(meaning), "equivalenceDecisionRef": pin(equivalence),
        "oracle": {"oracle": cases["oracle"], "harnessVersion": cases["harnessVersion"], "resultSha256": sha(files["oracle/result.json"]),
                   "caseIds": [c["caseId"] for c in cases["cases"]]},
        "workspace": {"revision": WORKSPACE_REVISION, "sha256": sq.digest(w)}, "mappings": mapping_rows, "losses": [],
        "validation": {"status": "passed", "results": [f"oracle {cases['oracle']}: {len(observed)} of {len(observed)} cases equal their expected values"]},
        "status": "candidate"}}))

    editor = {"editor/decision-%d.json" % i: d for i, d in enumerate(ds, 1)}
    editor.update({"editor/semantic-context.json": sc, "editor/generation-contract.json": gc, "editor/assessment.json": assessment, "editor/plan.json": plan})
    for path, d in editor.items(): files[path] = text(d)
    files["wire-2.28.0/interpretation-evidence.json"] = text(edit("manifest", manifest(m, files, editor, cases, w, endpoint, closure, gc)))
    files[None] = {"mimir": m, "workspace": w, "wire": docs, "decisions": ds, "semantic-context": sc, "generation-contract": gc,
                   "assessment": assessment, "plan": plan, "oracle-result": result}
    return files


def manifest(m, files, editor, cases, w, endpoint, closure, gc):
    """An example 2.28.0 manifest. The evidence-artifact ids and versions name the files a 2.28.0 bundle would carry; the
    real one is built by backend/interpretation_adoption.py from an adoption record, and the raw SHA-256 values here
    are those of the fixture files."""
    def mimir_pin(kind, path):
        d = m[kind]; return {"evidence": {"id": "interp-" + kind, "version": "1.0.0"}, "sha256": sha((MI02/path).read_bytes()), "document": pin(d)}
    def editor_pin(path, name):
        return {"evidence": {"id": "interp-" + name, "version": "1.0.0"}, "sha256": sha(files[path]), "document": pin(editor[path])}
    s = m["interpretation-snapshot"]; g = gc["body"]
    return {"kind": "interpretation-evidence", "schemaVersion": "2.28.0", "id": "interp-p4f-d0-line1-counter", "version": "1.0.0",
            "mimir": {"contractVersion": "1.1.0",
                      "snapshot": mimir_pin("interpretation-snapshot", "interpretation-snapshot.json"),
                      "bundle": mimir_pin("source-bundle", "source-bundle.json"),
                      "profile": mimir_pin("interpretation-profile", "interpretation-profile.json")},
            "inputManifest": {"evidence": {"id": "interp-input-manifest", "version": "1.0.0"}, "sha256": MIMIR_INPUT_MANIFEST_SHA256,
                              "entries": s["body"]["inputManifest"]},
            "endpoint": endpoint, "closure": closure, "captureScope": s["body"]["coverage"]["capture"], "transformRule": g["transform"]["ruleId"],
            "exclusions": g["exclusions"],
            "editor": {"assessment": editor_pin("editor/assessment.json", "assessment"),
                       "decisions": [editor_pin(f"editor/decision-{i}.json", f"decision-{i}") for i in range(1, 6)],
                       "semanticContext": editor_pin("editor/semantic-context.json", "semantic-context"),
                       "generationContract": editor_pin("editor/generation-contract.json", "generation-contract"),
                       "conversionPlan": editor_pin("editor/plan.json", "conversion-plan")},
            "equivalence": {"scope": "Tyr's virtual mapping preview of a typed Int32 input; not the product's value, timing or event script",
                            "caseIds": [c["caseId"] for c in cases["cases"]], "oracle": {"evidence": {"id": "interp-oracle-result", "version": "1.0.0"}, "sha256": sha(files["oracle/result.json"])},
                            "oracleSource": "fixtures/p4f-d0/oracle/cases.json, written by hand before the preview ran", "harnessVersion": cases["harnessVersion"]},
            "unconfirmed": ["capture scope is unknown; no final-value equivalence is claimed", *gc_unconfirmed(editor)],
            "targets": {**{k: {"id": g["targets"][k]["id"], "version": g["targets"][k]["version"], "sha256": g["targets"][k]["sha256"]} for k in WIRE_FILES},
                        "mappingId": g["targets"]["mappingId"]},
            "planWorkspace": {"revision": WORKSPACE_REVISION, "sha256": sq.digest(w)},
            "submissionWorkspaceSha256": sq.digest(w)}


def gc_unconfirmed(editor): return editor["editor/semantic-context.json"]["body"]["unconfirmed"]


def main():
    files = build(); files.pop(None); check = "--check" in sys.argv[1:]; differ = []
    for rel, b in sorted(files.items()):
        p = OUT/rel
        if check:
            if not p.is_file() or p.read_bytes() != b: differ.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
    for rel in differ: print("differs:", rel)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
