"""Synthetic fixtures for the wire 2.29.0 interpretation-evidence manifest (P4-F stage D, D1a).

Two clean scenarios, each built from one merged stage C candidate (RULES.md section 1): a clean wire set, the
generation contract pinned to it, the virtual run and the 2.16.0 conversion plan rebuilt with the merged code, a
workspace standing for the state after an adoption, and a full 2.29.0 proposal bundle with its manifest. Refused cases
are changes described in cases.json and applied by the test. No product file and no database. `--check` fails when a
generated file is out of date. Expected results live in oracle.json, written separately.

    python -B scripts/generate_interpretation_evidence_229.py          rewrite valid/
    python -B scripts/generate_interpretation_evidence_229.py --check  exit 1 if a generated file differs
"""
import copy, hashlib, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii
import interpretation_contracts_23 as c23, interpretation_contracts_211 as c211
import interpretation_virtual_runs_210 as v210, interpretation_virtual_runs_213 as v213
import interpretation_conversion_plans_216 as cp
import sample_quality as sq

OUT = R/"fixtures/solution-intake/interpretation-evidence-2.29.0"
SRC = R/"fixtures/solution-intake"
MIMIR = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
WIRE_KINDS = ("source-definition", "value-graph", "semantic-definition", "target-instance", "mapping-set")
CAPTURED = "2026-12-19T00:00:00Z"
REVISION = 2  # an empty Tyr store migrated to workspace 2.0 (revision 1), then this workspace saved
SCOPE_TEXT = "Tyr's virtual run of the listed cases on the clean wire set; not the product's value, timing or behaviour"
MEDIA = {"interp-snapshot": "application/vnd.yggdrasil.mimir.interpretation-snapshot+json",
         "interp-bundle": "application/vnd.yggdrasil.mimir.source-bundle+json",
         "interp-profile": "application/vnd.yggdrasil.mimir.interpretation-profile+json",
         "interp-semantic-context": "application/vnd.yggdrasil.tyr.semantic-context+json",
         "interp-decision": "application/vnd.yggdrasil.tyr.review-decision+json",
         "interp-generation-contract": "application/vnd.yggdrasil.tyr.generation-contract+json",
         "interp-virtual-run": "application/vnd.yggdrasil.tyr.virtual-run+json",
         "interp-conversion-plan": "application/vnd.yggdrasil.tyr.conversion-plan+json"}
SCENARIOS = {
    "g23-temp": {"folder": "generation-contract-2.3.0", "case": "temp", "run": "virtual-run-2.10.0/valid/g23-temp.json",
                 "keep": ["temp", "speed", "mode", "reset"], "elements": [], "check": c23.check_generation_contract_23, "runs": v210},
    "g211-recipe-a": {"folder": "generation-contract-2.11.0", "case": "recipe-a", "run": "virtual-run-2.13.0/valid/g211-recipe-a.json",
                      "keep": ["count", "temp", "a", "b", "e2"], "elements": [1, 3, 4], "check": c211.check_generation_contract_211, "runs": v213},
}


def text(value): return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
def sha(b): return hashlib.sha256(b).hexdigest()
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc
def refs(doc, key): return set(re.findall(r'"%s": \{"id": "([^"]+)"' % key, json.dumps(doc, ensure_ascii=False)))


def merged(spec):
    """The merged inputs of the scenario's contract check, as generate_conversion_plans_216 reads them."""
    F = SRC/spec["folder"]; meta = json.loads((F/"cases.json").read_text(encoding="utf-8"))
    case = next(c for c in meta["cases"] if c["case"] == spec["case"])
    folder = F/case.get("set", meta.get("set", "set"))
    raw = {k: (folder/f"{k}.json").read_bytes() for k in MIMIR}
    decisions_path = F/case.get("decisions", meta.get("decisions", "decisions.json"))
    context_path = F/case["context"]
    wire = [(e, (F/"wire"/e["file"]).read_bytes()) for e in json.loads((F/"wire/manifest.json").read_text(encoding="utf-8"))]
    return {"raw": raw, "mimir": {k: ii.load(folder/f"{k}.json") for k in MIMIR}, "decisions": ii.load(decisions_path),
            "context": ii.load(context_path), "contextRaw": context_path.read_bytes(), "contract": ii.load(F/case["contract"]),
            "wire": wire, "run": ii.load(SRC/spec["run"])}


def clean_wire(spec, wire):
    """{(kind, id, version): bytes} of RULES.md section 1, in the merged manifest order, new graphs after the rest."""
    docs = {(e["kind"], e["id"], e["version"]): (b, json.loads(b)) for e, b in wire}
    ms_key = next(k for k in docs if k[0] == "mapping-set"); ms = copy.deepcopy(docs[ms_key][1])
    kept = [m for m in ms["mappings"] if m["mappingId"] in spec["keep"]]
    new_graphs = {}
    if spec["elements"]:
        g_key = next(k for k in docs if k[0] == "value-graph" and k[1] == "syn-g211-element"); e2 = next(m for m in ms["mappings"] if m["mappingId"] == "e2")
        for i in spec["elements"]:
            g = copy.deepcopy(docs[g_key][1]); g["id"] = f"syn-g211-element-{i}"
            node = next(n for n in g["nodes"] if n["op"] == "array-element"); node["indices"] = [i]
            new_graphs[("value-graph", g["id"], g["version"])] = g
            m = copy.deepcopy(e2); m["mappingId"] = f"e{i}"; m["valueRef"]["graphRef"]["id"] = g["id"]
            idx = next(p for p in m["memberPath"] if p["kind"] == "index"); idx["indices"] = [i]
            kept.append(m)
    ms["mappings"] = kept
    graphs = {k: d for k, (_, d) in docs.items() if k[0] == "value-graph"}; graphs.update(new_graphs)
    used_graphs = set().union(*(refs(m, "graphRef") for m in kept)); used_sources = set().union(*(refs(m, "sourceRef") for m in kept))
    for k, g in graphs.items():
        if k[1] in used_graphs: used_sources |= refs(g, "sourceRef")
    out = {}
    for k, (b, d) in docs.items():
        if k == ms_key: out[k] = text(ms)
        elif k[0] == "source-definition" and k[1] not in used_sources: continue
        elif k[0] == "value-graph" and k[1] not in used_graphs: continue
        else: out[k] = b
    for k, g in new_graphs.items():
        if k[1] in used_graphs: out[k] = text(g)
    return out


def repin(contract, wire):
    """The contract's assembly pins set to the clean wire bytes (RULES.md section 1 step 2), stamped again."""
    c = copy.deepcopy(contract); a = c["body"]["assembly"]
    pins = [a[k] for k in ("sourceDefinition", "semanticDefinition", "targetInstance", "mappingSet") if k in a] + a.get("sources", []) + a.get("graphs", [])
    for p in pins: p["sha256"] = sha(wire[(p["kind"], p["id"], p["version"])])
    return stamp(c)


def workspace(wire):
    docs = {k: json.loads(b) for k, b in wire.items()}
    def of(kind): return [docs[k] for k in sorted(k for k in docs if k[0] == kind)]
    equipment = sorted({d["equipmentInstanceId"] for d in docs.values() if d.get("equipmentInstanceId")})
    return {"workspaceVersion": "2.0.0", "equipment": [{"id": e, "label": f"{e} (synthetic D1a fixture)"} for e in equipment], "connections": [],
            "sources": [{"definition": d, "label": d["id"], "note": "synthetic D1a fixture", "origin": "synthetic", "capturedAt": CAPTURED} for d in of("source-definition")],
            "semantics": of("semantic-definition"), "targets": of("target-instance"), "graphs": of("value-graph"), "mappings": of("mapping-set")}


def unconfirmed(capture, context, run):
    out = [] if capture == "declared-complete" else [f"capture scope is {capture}; no final-value equivalence is claimed"]
    out.append("no input bytes are carried: the Mimir set is synthetic")
    for k, v in context["body"].items():
        if isinstance(v, dict) and isinstance(v.get("confirmation"), dict) and v["confirmation"]["status"] != "confirmed":
            out.append(f"semantic context {k} is {v['confirmation']['status']}")
        if k == "validity" and isinstance(v, dict):
            for n, x in v.items():
                if isinstance(x, dict) and isinstance(x.get("confirmation"), dict) and x["confirmation"]["status"] != "confirmed":
                    out.append(f"semantic context validity.{n} is {x['confirmation']['status']}")
    out += [f"the virtual run does not cover {x}" for x in run["body"]["notCovered"]]
    out.append("runtime operation is not confirmed")
    return out


def scenario(name):
    spec = SCENARIOS[name]; m = merged(spec)
    wire = clean_wire(spec, m["wire"]); s, b, p = (m["mimir"][k] for k in MIMIR)
    contract = repin(m["contract"], wire)
    spec["check"](contract, s, b, p, m["decisions"], m["context"], wire)  # raises on refusal
    cases = [{k: c[k] for k in ("caseId", "evaluation", "samples")} for c in m["run"]["body"]["cases"]]
    expected = {c["caseId"]: c["expected"] for c in m["run"]["body"]["cases"]}
    run = spec["runs"].build(m["run"]["id"] + ".d1a", contract, wire, cases, expected)
    if run["body"]["status"] != "passed-in-scope" or run["body"]["summary"]["mismatched"]: raise SystemExit(f"{name}: the rebuilt run does not pass")
    given = {"inputs": {"snapshot": s, "bundle": b, "profile": p, "decisions": m["decisions"], "context": m["context"]}, "wire": wire}
    plan = cp.build(f"synthetic/d1a/plan-{name}", contract, given, run)
    if plan["body"]["status"] != "candidate": raise SystemExit(f"{name}: the rebuilt plan is {plan['body']['status']}: {plan['body']['blockers']}")
    if plan["body"]["basis"]["workspace"] != cp.workspace(contract, given, run): raise SystemExit(f"{name}: plan workspace")
    w = workspace(wire)

    files = {}  # bundle path -> bytes
    carried = [("interp-snapshot", m["raw"]["interpretation-snapshot"], s), ("interp-bundle", m["raw"]["source-bundle"], b),
               ("interp-profile", m["raw"]["interpretation-profile"], p), ("interp-semantic-context", m["contextRaw"], m["context"])]
    carried += [(f"interp-decision-{i}", text(d), d) for i, d in enumerate(m["decisions"], 1)]
    carried += [("interp-generation-contract", text(contract), contract), ("interp-virtual-run", text(run), run), ("interp-conversion-plan", text(plan), plan)]
    equipment = sorted({json.loads(x).get("equipmentInstanceId") for x in wire.values()} - {None})
    entries = []
    def artifact(aid, data_path, data, media):
        files[data_path] = data
        art = {"kind": "evidence-artifact", "schemaVersion": "1.1.0", "id": aid, "version": "1.0.0", "origin": "synthetic",
               "file": {"path": data_path, "sha256": sha(data), "mediaType": media}, "capturedAt": CAPTURED, "product": None, "scope": equipment}
        files["evidence/" + aid + ".json"] = text(art); entries.append(("evidence/" + aid + ".json", art))
    for k, data in wire.items():
        path = f"wire/{k[0]}/{k[1]}.json"; files[path] = data; entries.append((path, json.loads(data)))
    for aid in sorted(set(re.findall(r'"artifactId": "([^"]+)"', b"".join(wire.values()).decode("utf-8")))):
        artifact(aid, f"data/notes/{aid}.txt", f"synthetic D1a note for {aid}\n".encode("utf-8"), "text/plain")
    pins = {}
    for aid, data, doc in carried:
        artifact(aid, f"data/interp/{aid}.json", data, MEDIA["interp-decision" if aid.startswith("interp-decision-") else aid])
        pins[aid] = {"evidence": {"id": aid, "version": "1.0.0"}, "sha256": sha(data),
                     "document": {"kind": doc["kind"], "contractVersion": None if doc["kind"] in MIMIR else doc["contractVersion"],
                                  "id": doc["id"], "version": doc["version"], "digest": doc["digest"]}}
    g = contract["body"]; rb = run["body"]
    rows = [[d["kind"], d["id"], d["version"], d["digest"]] for d in [contract, run, s, b, p, m["context"]] + list(m["decisions"])]
    rows += [[k[0], k[1], k[2], sha(v)] for k, v in wire.items()]
    manifest = {"kind": "interpretation-evidence", "schemaVersion": "2.29.0", "id": f"interp-d1a-{name}", "version": "1.0.0",
                "mimir": {"contractVersion": "1.1.0", "profileClass": "synthetic", "snapshot": pins["interp-snapshot"],
                          "bundle": pins["interp-bundle"], "profile": pins["interp-profile"]},
                "inputManifest": {"entries": s["body"]["inputManifest"], "bytesCarried": False},
                "endpoint": g["endpoint"], "closure": g["closure"], "captureScope": g["captureScope"], "exclusions": g["exclusions"],
                "scope": {"policy": "one-endpoint-closure"},
                "editor": {"semanticContext": pins["interp-semantic-context"],
                           "decisions": [pins[f"interp-decision-{i}"] for i in range(1, len(m["decisions"]) + 1)],
                           "generationContract": pins["interp-generation-contract"], "virtualRun": pins["interp-virtual-run"],
                           "conversionPlan": pins["interp-conversion-plan"]},
                "planInputs": [{"kind": r[0], "id": r[1], "version": r[2], "sha256": r[3]} for r in sorted(rows)],
                "planBasis": plan["body"]["basis"],
                "status": {"businessFit": g["businessFit"]["status"], "virtualTest": rb["status"], "signedApproval": "not-requested", "runtimeConfirmation": "unknown"},
                "equivalence": {"engine": rb["engine"], "caseIds": [c["caseId"] for c in rb["cases"]], "notCovered": rb["notCovered"], "scope": SCOPE_TEXT},
                "unconfirmed": unconfirmed(g["captureScope"], m["context"], run),
                "targets": plan["body"]["target"],
                "adoption": {"workspaceRevision": REVISION, "workspaceSha256": sq.digest(w), "idempotencyKey": f"d1a-{name}"}}
    files["interpretation/0.json"] = text(manifest); entries.append(("interpretation/0.json", manifest))
    proposal = {"kind": "mapping-proposal", "schemaVersion": "2.29.0", "id": f"p4f-d1a-{name}", "version": "1.0.0", "baseRelease": None,
                "files": [{"path": path, "kind": d["kind"], "id": d["id"], "version": d["version"], "sha256": sha(files[path])} for path, d in sorted(entries, key=lambda x: x[0])]}
    files["proposal.json"] = text(proposal)
    return files, text(w)


M = "interpretation/0.json"
OTHER = "0" * 63 + "1"  # a SHA-256 no carried file has
SC_BOTH = {"evidence": {"id": "interp-semantic-context", "version": "1.0.0"}, "sha256": "0000000000000000000000000000000000000000000000000000000000000001", "document": {"kind": "semantic-context", "contractVersion": "2.3.0", "id": "synthetic/gc23/context-temp", "version": "1.0.0", "digest": "0000000000000000000000000000000000000000000000000000000000000001"}}  # the g23-temp semantic-context pin with a wrong SHA-256 and a wrong digest
CASES = [  # (case, base scenario, change): one change each, RULES.md section 8
    ("valid-g23-temp", "g23-temp", None),
    ("valid-g211-recipe-a", "g211-recipe-a", None),
    ("proposal-2-28-0", "g23-temp", {"op": "set", "file": "proposal.json", "pointer": "/schemaVersion", "value": "2.28.0"}),
    ("manifest-2-28-0", "g23-temp", {"op": "set", "file": M, "pointer": "/schemaVersion", "value": "2.28.0"}),
    ("two-manifests", "g23-temp", {"op": "copy", "file": M, "to": "interpretation/1.json", "pointer": "/id", "value": "interp-d1a-copy"}),
    ("subject-2-4-0", "g23-temp", {"op": "set", "file": M, "pointer": "/editor/generationContract/document/contractVersion", "value": "2.4.0"}),
    ("subject-shape", "g23-temp", {"op": "set", "file": M, "pointer": "/targets/shape", "value": "source"}),
    ("pin-hash", "g23-temp", {"op": "set", "file": M, "pointer": "/editor/semanticContext/sha256", "value": OTHER}),
    ("media-type", "g23-temp", {"op": "set", "file": "evidence/interp-virtual-run.json", "pointer": "/file/mediaType", "value": "application/json"}),
    ("target-hash", "g211-recipe-a", {"op": "set", "file": M, "pointer": "/targets/mappingSet/sha256", "value": OTHER}),
    ("target-source-missing", "g211-recipe-a", {"op": "set", "file": M, "pointer": "/targets/sources/0/id", "value": "syn-g211-missing"}),
    ("plan-input-dropped", "g23-temp", {"op": "remove", "file": M, "pointer": "/planInputs/13"}),
    ("plan-input-wire", "g23-temp", {"op": "set", "file": M, "pointer": "/planInputs/3/sha256", "value": OTHER}),
    ("approval-claimed", "g23-temp", {"op": "set", "file": M, "pointer": "/status/signedApproval", "value": "approved"}),
    ("runtime-confirmed", "g23-temp", {"op": "set", "file": M, "pointer": "/status/runtimeConfirmation", "value": "confirmed"}),
    ("business-fit-unknown", "g211-recipe-a", {"op": "set", "file": M, "pointer": "/status/businessFit", "value": "unknown"}),
    ("virtual-test-not-run", "g211-recipe-a", {"op": "set", "file": M, "pointer": "/status/virtualTest", "value": "not-run"}),
    ("product-profile", "g23-temp", {"op": "set", "file": M, "pointer": "/mimir/profileClass", "value": "product"}),
    ("bytes-carried", "g23-temp", {"op": "set", "file": M, "pointer": "/inputManifest/bytesCarried", "value": True}),
    ("not-candidate", "g211-recipe-a", {"op": "set", "file": M, "pointer": "/planBasis/workspace", "value": None}),
    ("d0-manifest", "g23-temp", {"op": "replace", "file": M, "from": "fixtures/p4f-d0/wire-2.28.0/interpretation-evidence.json"}),
    ("proposal-2-27-0", "g23-temp", {"op": "set", "file": "proposal.json", "pointer": "/schemaVersion", "value": "2.27.0"}),
    ("artifact-hash", "g23-temp", {"op": "set", "file": "evidence/interp-semantic-context.json", "pointer": "/file/sha256", "value": OTHER}),
    ("data-changed", "g23-temp", {"op": "set", "file": "data/interp/interp-semantic-context.json", "pointer": "/id", "value": "synthetic/gc23/context-other"}),
    ("decision-pin-hash", "g211-recipe-a", {"op": "set", "file": M, "pointer": "/editor/decisions/0/sha256", "value": OTHER}),
    ("pin-hash-and-digest", "g23-temp", {"op": "set", "file": M, "pointer": "/editor/semanticContext", "value": SC_BOTH}),
]


def cases_json():
    return text({"about": "Cases for RULES.md section 8: a valid bundle, or one change applied to it; every proposal entry's SHA-256 is recomputed after the change.",
                 "cases": [{"case": c, "base": f"valid/{b}", "change": ch} for c, b, ch in CASES]})


def build():
    """{relative path under OUT: bytes} for every generated file."""
    out = {"cases.json": cases_json()}
    for name in SCENARIOS:
        bundle, w = scenario(name); out[f"valid/{name}.workspace.json"] = w
        for rel, data in bundle.items(): out[f"valid/{name}/{rel}"] = data
    return out


def main(check):
    files = build(); differ = []
    for rel, data in sorted(files.items()):
        p = OUT/rel
        if check:
            if not p.is_file() or p.read_bytes() != data: differ.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    if check:
        present = {str(p.relative_to(OUT)).replace("\\", "/") for p in (OUT/"valid").rglob("*") if p.is_file()} if (OUT/"valid").is_dir() else set()
        differ += sorted(present - set(files))
    for rel in differ: print("differs:", rel)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv[1:]))
