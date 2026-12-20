"""P4-F D3a-1: workspace records of adopted 2.16.0 candidates (fixtures/solution-intake/adoption-216/RULES.md).

An adoption of a stage C candidate (D3a-2) appends a record with recordVersion 2.0.0 to the opt-in workspace section
`interpretationAdoptions`, the section the D0 records (recordVersion 1.0.0, interpretation_adoption) use, so keys,
adopted documents and receipts share one namespace. This module holds what the workspace needs from such a record:

- the record's shape, checked with the section (interpretation_adoption.check_section dispatches by recordVersion);
- the adopted source rows: their definitions keep the evidence references they were adopted with (the bytes the plan
  pinned), so the manual-evidence rule of the editor (server.check_state) is checked on a projection, as for imported
  rows (import_files.projection), and never on the adopted bytes;
- the package: the adopted source definitions are written as they are, and every evidence artifact the adopted
  documents cite gets a note Tyr writes from the record alone, which says it is not a manual review.

D3a-2 adds the adoption itself (`adopt`, fixtures/solution-intake/adoption-216-api/RULES.md): one request names one
stored candidate plan; its wire documents and their references are committed to the workspace in one save, with the
record and the bytes the plan was computed with.

D3b submits (`carry`, fixtures/solution-intake/submission-229/RULES.md): a selection holding the documents of one
2.0.0 record goes out as a 2.29.0 proposal whose manifest the D1b builder assembles from the stored evidence bytes,
the record's adoption values and the adopted bytes; nothing is read from the sidecar.
"""
import re
import validate_contracts as vc

RECORD_VERSION = "2.0.0"
STORAGE = "workspace-commit"
KEY = re.compile(r"^[a-z][a-z0-9._-]{0,99}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
ARTIFACT = re.compile(r"^[a-z0-9][a-z0-9._-]{0,99}$")
STAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
KINDS = ("source-definition", "value-graph", "semantic-definition", "target-instance", "mapping-set")
SECTIONS = {"source-definition": "sources", "value-graph": "graphs", "semantic-definition": "semantics",
            "target-instance": "targets", "mapping-set": "mappings"}
PLAN_KEYS = ("kind", "contractVersion", "id", "version", "digest")
EVIDENCE_ROLES = re.compile(r"^(snapshot|bundle|profile|context|contract|run|plan|plan-wire|decision-[1-9][0-9]?)$")
RECORD_KEYS = {"recordVersion", "storage", "idempotencyKey", "requestSha256", "adoptedAt", "plan", "evidence", "generated",
               "citedArtifacts", "before", "after"}
RESERVED = ("manual-", "import-", "interp-")


def is_candidate(record): return isinstance(record, dict) and record.get("recordVersion") == RECORD_VERSION


def records(state):
    section = state.get("interpretationAdoptions")
    return [r for r in section if is_candidate(r)] if isinstance(section, list) else []


def _bad(): return ValueError("interpretationAdoptions: invalid record")


def check_record(r, keys, generated):
    """Shape of one 2.0.0 record (RULES.md section 2); `keys` and `generated` are shared with the D0 records."""
    if not isinstance(r, dict) or set(r) != RECORD_KEYS or r["storage"] != STORAGE: raise _bad()
    if not isinstance(r["idempotencyKey"], str) or not KEY.fullmatch(r["idempotencyKey"]) or r["idempotencyKey"] in keys: raise _bad()
    keys.add(r["idempotencyKey"])
    if not isinstance(r["requestSha256"], str) or not SHA.fullmatch(r["requestSha256"]): raise _bad()
    if not isinstance(r["adoptedAt"], str) or not STAMP.fullmatch(r["adoptedAt"]): raise _bad()
    p = r["plan"]
    if not isinstance(p, dict) or set(p) != set(PLAN_KEYS) or not all(isinstance(p[k], str) for k in PLAN_KEYS) or p["kind"] != "conversion-plan": raise _bad()
    ev = r["evidence"]
    if not isinstance(ev, dict) or not ev or any(not EVIDENCE_ROLES.fullmatch(k) or not isinstance(v, str) or not SHA.fullmatch(v) for k, v in ev.items()): raise _bad()
    gen = r["generated"]
    if not isinstance(gen, list) or not gen: raise _bad()
    order = []
    for g in gen:
        if not isinstance(g, dict) or set(g) != {"kind", "id", "version", "sha256"} or g["kind"] not in KINDS: raise _bad()
        if not all(isinstance(g[k], str) for k in ("id", "version")) or not isinstance(g["sha256"], str) or not SHA.fullmatch(g["sha256"]): raise _bad()
        if (g["kind"], g["id"]) in generated: raise _bad()
        generated.add((g["kind"], g["id"])); order.append((KINDS.index(g["kind"]), g["id"]))
    if order != sorted(order): raise _bad()
    arts = r["citedArtifacts"]
    if not isinstance(arts, list) or arts != sorted(set(arts)) or any(not isinstance(a, str) or not ARTIFACT.fullmatch(a) or a.startswith(RESERVED) for a in arts): raise _bad()
    b, a = r["before"], r["after"]
    if not (isinstance(b, dict) and set(b) == {"revision", "workspaceSha256"} and type(b["revision"]) is int and b["revision"] >= 1
            and isinstance(b["workspaceSha256"], str) and SHA.fullmatch(b["workspaceSha256"])
            and isinstance(a, dict) and set(a) == {"revision"} and a["revision"] == b["revision"] + 1): raise _bad()


def _cited(doc):
    """Every evidenceRefs[].artifactId in the document, at any depth."""
    out = set()
    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "evidenceRefs" and isinstance(v, list): out.update(e["artifactId"] for e in v if isinstance(e, dict) and isinstance(e.get("artifactId"), str))
                walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(doc)
    return out


def _present(state, record):
    """The adopted documents of the record still in the workspace: [(kind, document)]."""
    out = []
    for g in record["generated"]:
        rows = state.get(SECTIONS[g["kind"]]) or []
        for row in rows:
            doc = row.get("definition") if g["kind"] == "source-definition" and isinstance(row, dict) else row
            if isinstance(doc, dict) and doc.get("id") == g["id"]: out.append((g["kind"], doc))
    return out


def check_workspace(state):
    """RULES.md section 3, after every record's shape is known to be valid: the artifacts the adopted documents cite
    are exactly the record's, no two records name one artifact, and no artifact id is one Tyr writes itself."""
    seen = set()
    for r in records(state):
        cited = set()
        for _, doc in _present(state, r): cited |= _cited(doc)
        if not cited <= set(r["citedArtifacts"]): raise ValueError("interpretationAdoptions: an adopted document cites an artifact its record does not name")
        if seen & set(r["citedArtifacts"]): raise ValueError("interpretationAdoptions: two records name one artifact")
        seen |= set(r["citedArtifacts"])


def adopted_sources(state):
    """Source ids adopted by a 2.0.0 record (RULES.md section 3); malformed records give nothing (the section check
    refuses them)."""
    out = set()
    for r in records(state):
        for g in r.get("generated") or []:
            if isinstance(g, dict) and g.get("kind") == "source-definition" and isinstance(g.get("id"), str): out.add(g["id"])
    return out


def note(record):
    """The text of every note the record's cited artifacts name (RULES.md section 4)."""
    p = record["plan"]
    return (f"Adopted by Tyr adoption {record['idempotencyKey']} from conversion plan {p['id']} {p['version']} (digest {p['digest']}).\n"
            "The adopted documents cite this note. Tyr wrote it at adoption from the adoption record; it is not a manual review "
            "and it is no product evidence.\n").encode("utf-8")


def build(state, folder, proposal):
    """RULES.md section 4: the adopted source definitions as they are, and one note and evidence artifact per artifact
    an adopted document still in the workspace cites. Called from workspace_v2.build after the projected package is written."""
    adopted = adopted_sources(state)
    for i, row in enumerate(state["sources"]):
        if row["definition"]["id"] in adopted:
            path = "sources/" + str(i) + ".json"; vc.save(folder/path, row["definition"])
            next(e for e in proposal["files"] if e["path"] == path)["sha256"] = vc.hashed(folder/path)
    for r in records(state):
        present = _present(state, r); cited = set().union(*(_cited(doc) for _, doc in present)) if present else set()
        scope = sorted({doc["equipmentInstanceId"] for _, doc in present if isinstance(doc.get("equipmentInstanceId"), str)})
        for aid in [a for a in r["citedArtifacts"] if a in cited]:
            data = "data/notes/" + aid + ".txt"
            (folder/"data/notes").mkdir(parents=True, exist_ok=True); (folder/data).write_bytes(note(r))
            art = {"kind": "evidence-artifact", "schemaVersion": "1.1.0", "id": aid, "version": "1.0.0", "origin": "synthetic",
                   "file": {"path": data, "sha256": vc.hashed(folder/data), "mediaType": "text/plain"}, "capturedAt": r["adoptedAt"],
                   "product": None, "scope": scope}
            rel = "evidence/" + aid + ".json"; vc.save(folder/rel, art)
            proposal["files"].append({"path": rel, "kind": art["kind"], "id": aid, "version": "1.0.0", "sha256": vc.hashed(folder/rel)})


# ---- adoption (D3a-2, fixtures/solution-intake/adoption-216-api/RULES.md) -------------------------------------------
REQUEST = ("idempotencyKey", "expectedRevision", "workspaceSha256", "plan")
REFS = {"sourceRef": "source-definition", "graphRef": "value-graph", "semanticDefinitionRef": "semantic-definition",
        "targetInstanceRef": "target-instance"}
MAX_CLOSURE = 256


def _fault(point): pass  # Test-only process interruption seam ("after-commit").


def _refuse(status, code, detail=""):
    import interpretation_sidecar as sc
    raise sc.Refused(status, code, detail)


def request_sha256(value):
    """SHA-256 of the JCS form of {plan, workspaceSha256}: the key and the expected revision are not part of it, so a
    retry after a crash names the same request."""
    import hashlib, interpretation_intake as ii
    return hashlib.sha256(ii.jcs({"plan": value["plan"], "workspaceSha256": value["workspaceSha256"]}).encode("utf-8")).hexdigest()


def _request(value):
    if not isinstance(value, dict) or set(value) != set(REQUEST): _refuse(422, "adoption.request", "fields")
    if not isinstance(value["idempotencyKey"], str) or not KEY.fullmatch(value["idempotencyKey"]): _refuse(422, "adoption.request", "idempotencyKey")
    if type(value["expectedRevision"]) is not int or value["expectedRevision"] < 1: _refuse(422, "adoption.request", "expectedRevision")
    if not isinstance(value["workspaceSha256"], str) or not SHA.fullmatch(value["workspaceSha256"]): _refuse(422, "adoption.request", "workspaceSha256")
    p = value["plan"]
    if not (isinstance(p, dict) and set(p) == set(PLAN_KEYS) and all(isinstance(p[k], str) for k in PLAN_KEYS) and p["kind"] == "conversion-plan"):
        _refuse(422, "adoption.request", "plan")


def _refs(doc):
    """(kind, id, version) of every wire document the document references by a *Ref object."""
    out = set()
    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in REFS and isinstance(v, dict) and isinstance(v.get("id"), str) and isinstance(v.get("version"), str):
                    out.add((REFS[k], v["id"], v["version"]))
                walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(doc)
    return out


def closure(target, stored):
    """The plan target's wire documents and every wire document they reference, transitively: {(kind, id, version):
    bytes}, each one stored in the sidecar. Refused when one is not stored or one (kind, id) appears in two versions."""
    import interpretation_evidence as ie, interpretation_intake as ii
    todo = [(p["kind"], p["id"], p["version"]) for p in ie._wire_pins(target)]; out = {}
    while todo:
        key = todo.pop()
        if key in out: continue
        if key not in stored: _refuse(422, "adoption.closure", "/".join(key))
        out[key] = stored[key]
        if len(out) > MAX_CLOSURE: _refuse(422, "adoption.closure", "too many documents")
        todo += sorted(_refs(ii.parse(stored[key].decode("utf-8"))))
    if len({(k, i) for k, i, _ in out}) != len(out): _refuse(422, "adoption.closure", "two versions of one document")
    return out


def _row_note(key, plan):
    return (f"Adopted by Tyr adoption {key} from conversion plan {plan['id']} {plan['version']}. This note is not a manual review; "
            "the definition keeps the evidence references it was adopted with.")


def place(state, docs, key, plan, at):
    """The new workspace with the adopted documents added; Refused when one is already adopted or already present."""
    import copy
    taken = {(g.get("kind"), g.get("id")) for r in (state.get("interpretationAdoptions") or []) for g in (r.get("generated") or [])}
    new = copy.deepcopy(state)
    for kind, did, version in sorted(docs, key=lambda k: (KINDS.index(k[0]), k[1])):
        if (kind, did) in taken: _refuse(409, "adoption.already-adopted", kind + ":" + did)
        rows = new.setdefault(SECTIONS[kind], [])
        ids = [(x.get("definition") or {}).get("id") if kind == "source-definition" else x.get("id") for x in rows if isinstance(x, dict)]
        if did in ids: _refuse(409, "adoption.document-present", kind + ":" + did)
        doc = docs[(kind, did, version)]
        rows.append({"definition": doc, "label": did, "note": _row_note(key, plan), "origin": "synthetic", "capturedAt": at}
                    if kind == "source-definition" else doc)
    return new


def adopt(store, value, check_state):
    """D3a-2 RULES.md section 3, in order. Returns the adoption's result (interpretation_adoption.result)."""
    from datetime import datetime, timezone
    import interpretation_adoption as ia, interpretation_evidence as ie, interpretation_intake as ii, sample_quality as sq
    _request(value)
    key = value["idempotencyKey"]; request_sha = request_sha256(value)
    current, state, _ = ia._current(store)
    mine = [r for r in (state.get(ia.SECTION) or []) if isinstance(r, dict) and r.get("idempotencyKey") == key]
    if mine:
        if not is_candidate(mine[0]) or mine[0]["requestSha256"] != request_sha: _refuse(409, "adoption.key-conflict", key)
        return _result(store, key)
    if value["expectedRevision"] != current or value["workspaceSha256"] != sq.digest(state):
        _refuse(409, "adoption.workspace-changed", f"the workspace is at revision {current}")
    if not (isinstance(state, dict) and state.get("workspaceVersion") == "2.0.0"): _refuse(422, "adoption.workspace-version", "2.0 workspace required")
    plan_doc, carried, plan_wire, stored = ie.read(store.path, dict(value["plan"]))
    if plan_doc["body"]["status"] != "candidate": _refuse(422, "adoption.not-candidate", ",".join(plan_doc["body"]["blockers"]))
    raw = closure(plan_doc["body"]["target"], stored)
    docs = {}
    for k, b in raw.items():
        d = ii.parse(b.decode("utf-8"))
        if ia.text(d) != b: _refuse(422, "adoption.wire-bytes", "/".join(k))
        docs[k] = d
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new = place(state, docs, key, value["plan"], at)
    cited = sorted(set().union(*(_cited(d) for d in docs.values())))
    if any(a.startswith(RESERVED) or not ARTIFACT.fullmatch(a) for a in cited): _refuse(422, "adoption.artifact-reserved", "an adopted document cites an id Tyr writes itself")
    named = {a for r in records(state) for a in r["citedArtifacts"]}
    if named & set(cited): _refuse(409, "adoption.artifact-shared", "another adoption names " + sorted(named & set(cited))[0])
    files = {"snapshot": carried["snapshot"], "bundle": carried["bundle"], "profile": carried["profile"], "context": carried["context"],
             "contract": carried["contract"], "run": carried["run"], "plan": carried["plan"],
             "plan-wire": ii.jcs(sorted([list(k) + [h] for k, h in plan_wire.items()])).encode("utf-8")}
    files.update({f"decision-{i}": b for i, b in enumerate(carried["decisions"], 1)})
    record = {"recordVersion": RECORD_VERSION, "storage": STORAGE, "idempotencyKey": key, "requestSha256": request_sha, "adoptedAt": at,
              "plan": dict(value["plan"]), "evidence": {r: ia.sha(b) for r, b in sorted(files.items())},
              "generated": [{"kind": k[0], "id": k[1], "version": k[2], "sha256": ia.sha(raw[k])} for k in sorted(raw, key=lambda k: (KINDS.index(k[0]), k[1]))],
              "citedArtifacts": cited, "before": {"revision": current, "workspaceSha256": value["workspaceSha256"]}, "after": {"revision": current + 1}}
    new["interpretationAdoptions"] = list(state.get("interpretationAdoptions") or []) + [record]
    try: check_state(new)
    except (ValueError, TypeError, KeyError) as e: _refuse(422, "adoption.workspace-invalid", str(e))
    # The manifest D3b will submit must be buildable from what is adopted now (D1b builder, same bytes). A save that
    # loses the race to another save is refused by Store.save (409) and writes nothing.
    ie.assemble(carried, plan_wire, raw, {"workspaceRevision": current + 1, "workspaceSha256": sq.digest(new), "idempotencyKey": key}, at)
    store.save(current, new, adoption={"record": record, "files": files})
    _fault("after-commit")
    return _result(store, key)


def _result(store, key):
    """interpretation_adoption.result, its refusals given the sidecar's status and code form."""
    import interpretation_adoption as ia
    try: return ia.result(store, key)
    except ia.Refused as e: _refuse(409, e.code, str(e))


def carry(records, selected, raw, evidence):
    """D3b (submission-229 RULES.md section 2): the 2.29.0 additions for the one 2.0.0 adoption whose documents the
    selection holds. `raw` maps each selected (kind, id, version) to the bytes the bundle carries; `evidence` is
    interpretation_adoption.stored(connection). Returns ([(path, bytes)], proposal entries, manifest)."""
    import hashlib, json, interpretation_evidence as ie, interpretation_sidecar as sc
    def sha(b): return hashlib.sha256(b).hexdigest()
    if len(records) != 1 or not is_candidate(records[0]):
        raise ValueError("A 2.29.0 proposal carries one interpretation-evidence manifest: select the documents of one adoption")
    r = records[0]; key = r["idempotencyKey"]
    if evidence is None:
        raise ValueError("Adopted interpretation documents travel only in a 2.29.0 proposal with the manifest built from the stored adoption record")
    row = evidence.get(key)
    if row is None or row["record"] != r: raise ValueError("Adoption evidence missing or stale; adopt again")
    if row["damaged"]: raise ValueError("Adoption evidence damaged: the stored bytes of " + ", ".join(sorted(row["damaged"])) + " no longer match their SHA-256")
    files = row["files"]
    if set(files) != set(r["evidence"]) or any(sha(files[role]) != h for role, h in r["evidence"].items()):
        raise ValueError("Adoption evidence missing or stale; adopt again")
    wire = {}
    for g in r["generated"]:
        k = (g["kind"], g["id"], g["version"])
        if k not in selected: raise ValueError("Adopted documents travel together: " + g["kind"] + ":" + g["id"] + " is not selected or changed version")
        if sha(raw[k]) != g["sha256"]: raise ValueError("Adopted document changed since adoption: " + g["kind"] + ":" + g["id"])
        wire[k] = raw[k]
    n = sum(1 for role in files if role.startswith("decision-"))
    carried = {role: files[role] for role in ("snapshot", "bundle", "profile", "context", "contract", "run", "plan")}
    carried["decisions"] = [files[f"decision-{i}"] for i in range(1, n + 1)]
    plan_wire = {(x[0], x[1], x[2]): x[3] for x in json.loads(files["plan-wire"])}
    adoption = {"workspaceRevision": row["afterRevision"], "workspaceSha256": row["afterWorkspaceSha256"], "idempotencyKey": key}
    try: return ie.assemble(carried, plan_wire, wire, adoption, r["adoptedAt"])
    except sc.Refused as e: raise ValueError(f"The interpretation evidence manifest cannot be built ({e.code}): adopt again") from e
