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

Nothing here adopts anything (D3a-2) and nothing submits: a selection holding adopted candidate documents is refused
by interpretation_adoption.carry until D3b.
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
