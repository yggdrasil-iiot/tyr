"""P4-F D0: explicit adoption of one Mimir snapshot endpoint into the workspace, and the 2.28.0 evidence it forces.

D0 interim storage. The adoption's authority is the workspace CAS: one Store.save writes the generated wire documents,
appends an immutable record to the opt-in workspace section `interpretationAdoptions`, and, in the same SQLite
transaction, stores the evidence bytes (the three Mimir documents as received, the external input manifest, the
editor documents and the oracle result) in tables of the same database. This stays here in P4-F B: the design
(docs/P4-F-SOLUTION-INTERPRETATION.md section 9) copies and pins adoption evidence inside the workspace transaction,
and the B sidecar (interpretation_sidecar) holds documents under review, never adoption evidence. STORAGE keeps its
value, which is part of the stored immutable records. A database that never adopts gets no table and no section.

Input: the bytes actually received, never a parsed copy. The plan and its companions are checked again here with
interpretation_intake.check_plan_d0 (status candidate required) and the external input manifest against the
snapshot and bundle. The plan pins the workspace it was validated on (revision and SHA-256, the workspace the
oracle preview ran on); the live workspace must still be exactly that one and must hold the generated wire
documents unchanged, otherwise the adoption is refused. Adoption then replaces the adopted source's manual
evidence note: the source was adopted from an interpretation snapshot and its evidence travels in the manifest.

Idempotency: the same key with the same request returns the stored result and makes no new revision; the same key
with a different request is a conflict; a stale expected revision is a conflict. The receipt file is regenerated
from the stored record, so a crash before commit leaves nothing and a crash after commit or after the receipt is
recovered by retrying with the same key.

Publication (publication.build) decides from the workspace section, not from a flag, whether a selection contains
adopted documents; such a selection is exported only as a 2.28.0 proposal carrying the manifest built here from
the stored record and evidence bytes.
"""
import base64, binascii, copy, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path
import interpretation_intake as ii
import interpretation_adoption_216 as ia216
import sample_quality as sq

SECTION = "interpretationAdoptions"
RECORD_VERSION = "1.0.0"
STORAGE = "d0-interim"
ADOPTIONS = "interpretation_adoptions"
EVIDENCE = "interpretation_adoption_evidence"
MAX_RECORDS = 64
MAX_FILE = 4 * 1024 * 1024
KEY = re.compile(r"^[a-z][a-z0-9._-]{0,99}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
WIRE = (("sourceDefinition", "source-definition", "sources"), ("semanticDefinition", "semantic-definition", "semantics"),
        ("targetInstance", "target-instance", "targets"), ("mappingSet", "mapping-set", "mappings"))
MIMIR_ROLES = (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile"))
EDITOR_ROLES = (("assessment", "assessment", "endpoint-assessment", "editor/assessment.json"),
                ("semanticContext", "semantic-context", "semantic-context", "editor/semantic-context.json"),
                ("generationContract", "generation-contract", "generation-contract", "editor/generation-contract.json"),
                ("conversionPlan", "conversion-plan", "conversion-plan", "editor/plan.json"))
MAX_DECISIONS = 32
EQUIVALENCE_SCOPE = {"int4-to-int32": "Tyr's virtual mapping preview of a typed Int32 input; not the product's value, timing or event script"}
MANIFEST_PATH = "interpretation/0.json"


class Refused(ValueError):
    def __init__(self, code, detail=""):
        super().__init__("Adoption refused: " + code + (" (" + detail + ")" if detail else "")); self.code = code


def _fault(point): pass  # Test-only process interruption seam ("before-commit", "after-commit", "after-receipt").


def sha(b): return hashlib.sha256(b).hexdigest()


def text(doc):
    """The bytes Tyr writes for a wire document (validate_contracts.save)."""
    return (json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def pin(doc, raw): return {"kind": doc["kind"], "id": doc["id"], "version": doc["version"], "digest": doc["digest"], "sha256": sha(raw)}


# ---- roles ----------------------------------------------------------------------------------------------------
# Every carried file: role -> (evidence-artifact id, mediaType, data path in the bundle). The ids, media types and
# paths are the ones the example manifest (fixtures/p4f-d0/wire-2.28.0) and Bifrost's receiving check use.

def roles(decisions):
    out = {"snapshot": ("interp-interpretation-snapshot", "application/vnd.yggdrasil.mimir.interpretation-snapshot+json", "mimir/interpretation-snapshot.json"),
           "bundle": ("interp-source-bundle", "application/vnd.yggdrasil.mimir.source-bundle+json", "mimir/source-bundle.json"),
           "profile": ("interp-interpretation-profile", "application/vnd.yggdrasil.mimir.interpretation-profile+json", "mimir/interpretation-profile.json"),
           "input-manifest": ("interp-input-manifest", "application/vnd.yggdrasil.mimir.input-manifest+json", "mimir/input-manifest.json"),
           "assessment": ("interp-assessment", "application/vnd.yggdrasil.tyr.endpoint-assessment+json", "editor/assessment.json")}
    for i in range(1, decisions + 1):
        out[f"decision-{i}"] = (f"interp-decision-{i}", "application/vnd.yggdrasil.tyr.review-decision+json", f"editor/decision-{i}.json")
    for _, role, kind, path in EDITOR_ROLES[1:]:
        out[role] = ("interp-" + role, f"application/vnd.yggdrasil.tyr.{kind}+json", path)
    out["oracle-result"] = ("interp-oracle-result", "application/vnd.yggdrasil.tyr.oracle-result+json", "oracle/result.json")
    return out


def _bytes(value, at):
    if not isinstance(value, str): raise Refused("adoption.request", at)
    try: raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError): raise Refused("adoption.request", at + ": base64")
    if not 0 < len(raw) <= MAX_FILE: raise Refused("adoption.request", at + ": size")
    return raw


def _exact(value, keys, at):
    if not isinstance(value, dict) or set(value) != set(keys): raise Refused("adoption.request", at)


def parse_request(request):
    """(key, revision, carried {role: bytes}, wire {wire key: bytes}). Bytes arrive base64-encoded."""
    _exact(request, ("idempotencyKey", "revision", "mimir", "inputManifest", "editor", "oracleResult", "wire"), "fields")
    key = request["idempotencyKey"]
    if not isinstance(key, str) or not KEY.fullmatch(key): raise Refused("adoption.request", "idempotencyKey")
    if type(request["revision"]) is not int or request["revision"] < 0: raise Refused("adoption.request", "revision")
    _exact(request["mimir"], [r for r, _ in MIMIR_ROLES], "mimir")
    _exact(request["editor"], ["decisions"] + [r for r, *_ in EDITOR_ROLES], "editor")
    _exact(request["wire"], [k for k, *_ in WIRE], "wire")
    ds = request["editor"]["decisions"]
    if not isinstance(ds, list) or not 1 <= len(ds) <= MAX_DECISIONS: raise Refused("adoption.request", "decisions")
    files = {r: _bytes(request["mimir"][r], "mimir." + r) for r, _ in MIMIR_ROLES}
    files["input-manifest"] = _bytes(request["inputManifest"], "inputManifest")
    files["assessment"] = _bytes(request["editor"]["assessment"], "editor.assessment")
    for i, d in enumerate(ds, 1): files[f"decision-{i}"] = _bytes(d, f"editor.decisions.{i}")
    for name, role, *_ in EDITOR_ROLES[1:]: files[role] = _bytes(request["editor"][name], "editor." + name)
    files["oracle-result"] = _bytes(request["oracleResult"], "oracleResult")
    wire = {k: _bytes(request["wire"][k], "wire." + k) for k, *_ in WIRE}
    return key, request["revision"], files, wire


def request_sha256(files, wire):
    """SHA-256 of the JCS form of {role: raw SHA-256} over every carried and wire file; the key and the expected
    revision are not part of it (a retry after a crash names the same request)."""
    value = {"carried": {r: sha(b) for r, b in files.items()}, "wire": {k: sha(b) for k, b in wire.items()}}
    return sha(ii.jcs(value).encode("utf-8"))


# ---- the check -------------------------------------------------------------------------------------------------

def _parse(raw, role):
    try: return ii.parse(raw.decode("utf-8"))
    except UnicodeDecodeError: raise Refused("adoption.document-invalid", role)
    except ii.Violation as e: raise Refused("adoption.document-invalid", role + ": " + e.code)


def check(files, wire):
    """Every received document checked again; returns the parsed documents. Refuses with one code."""
    d = {r: _parse(b, r) for r, b in files.items() if r not in ("input-manifest", "oracle-result")}
    decisions = [d[f"decision-{i}"] for i in range(1, sum(r.startswith("decision-") for r in d) + 1)]
    previous = None
    for x in decisions:
        if not isinstance(x, dict) or not isinstance(x.get("body"), dict) or x["body"].get("previousDecisionDigest") != previous:
            raise Refused("adoption.decision-order", str(x.get("id") if isinstance(x, dict) else None))
        previous = x.get("digest")
    wire_docs = {k: _parse(b, "wire." + k) for k, b in wire.items()}
    for k, kind, _ in WIRE:
        if not isinstance(wire_docs[k], dict) or wire_docs[k].get("kind") != kind: raise Refused("adoption.wire-kind", k)
    keyed = {(x["kind"], x["id"], x["version"]): wire[k] for k, x in wire_docs.items()}
    s, b, p, plan = d["snapshot"], d["bundle"], d["profile"], d["conversion-plan"]
    try:
        ii.check_pinned(s, b, p)
        ii.check_plan_d0(plan, d["assessment"], s, p, decisions, bundle=b, semantic_context=d["semantic-context"],
                         generation_contract=d["generation-contract"], wire=keyed, oracle_result=files["oracle-result"])
    except ii.Violation as e:
        raise Refused(e.code, str(e))
    except (KeyError, TypeError, AttributeError) as e:
        raise Refused("adoption.document-invalid", str(e))
    if plan["body"]["status"] != "candidate": raise Refused("adoption.plan-not-candidate", plan["body"]["status"])
    targets = d["generation-contract"]["body"]["targets"]
    for k, kind, _ in WIRE:
        t = targets[k]
        if (kind, t["id"], t["version"], t["sha256"]) != (wire_docs[k]["kind"], wire_docs[k]["id"], wire_docs[k]["version"], sha(wire[k])):
            raise Refused("adoption.wire-target", k)
    m = _parse(files["input-manifest"], "input-manifest")
    entries = s["body"]["inputManifest"]; arts = b["body"]["artifacts"]
    try:
        ok = (len(entries) == 1 and len(arts) == 1 and entries[0] == {"artifactId": m["artifactId"], "sha256": m["sha256"]}
              and (arts[0]["artifactId"], arts[0]["sha256"], arts[0]["sizeBytes"]) == (m["artifactId"], m["sha256"], m["sizeBytes"]))
    except (KeyError, TypeError): ok = False
    if not ok: raise Refused("adoption.input-manifest", "the external input manifest does not name the snapshot's one input")
    d.update(decisions=decisions, wire=wire_docs, inputManifest=m, oracle=_parse(files["oracle-result"], "oracle-result"))
    return d


# ---- workspace section -------------------------------------------------------------------------------------------

RECORD_KEYS = {"recordVersion", "storage", "idempotencyKey", "requestSha256", "adoptedAt", "plan", "assessment", "decisions",
               "semanticContext", "generationContract", "mimir", "inputManifest", "oracleResult", "endpoint", "generated",
               "mappingId", "before", "after"}
PIN_KEYS = {"kind", "id", "version", "digest", "sha256"}


def check_section(state):
    """The opt-in section's shape: immutable adoption records, one per key. Called from workspace_v2.check."""
    if SECTION not in state: return
    records = state[SECTION]
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_RECORDS: raise ValueError(SECTION + ": expected list (1 to 64)")
    keys, generated = set(), set()
    for r in records:
        # D3a-1: a 2.0.0 record is an adopted 2.16.0 candidate (interpretation_adoption_216); keys and adopted
        # documents are one namespace across both versions.
        try: (ia216.check_record if ia216.is_candidate(r) else _record)(r, keys, generated)
        except (KeyError, TypeError, AttributeError): raise ValueError(SECTION + ": invalid record")
    ia216.check_workspace(state)


def _record(r, keys, generated):
    def bad(): return ValueError(SECTION + ": invalid record")
    if not isinstance(r, dict) or set(r) != RECORD_KEYS or r["recordVersion"] != RECORD_VERSION or r["storage"] != STORAGE: raise bad()
    if not isinstance(r["idempotencyKey"], str) or not KEY.fullmatch(r["idempotencyKey"]) or r["idempotencyKey"] in keys: raise bad()
    keys.add(r["idempotencyKey"])
    if not isinstance(r["decisions"], list) or not r["decisions"] or not isinstance(r["mimir"], dict) or set(r["mimir"]) != {k for k, _ in MIMIR_ROLES}: raise bad()
    pins = [r[k] for k in ("plan", "assessment", "semanticContext", "generationContract")] + list(r["decisions"]) + [r["mimir"][k] for k, _ in MIMIR_ROLES]
    if any(not isinstance(x, dict) or set(x) != PIN_KEYS or not SHA.fullmatch(str(x["sha256"])) for x in pins): raise bad()
    gen = r["generated"]
    if not isinstance(gen, list) or [g.get("kind") for g in gen] != [kind for _, kind, _ in WIRE]: raise bad()
    for g in gen:
        if set(g) != {"kind", "id", "version", "sha256"} or (g["kind"], g["id"]) in generated: raise bad()
        generated.add((g["kind"], g["id"]))
    if not (isinstance(r["before"], dict) and set(r["before"]) == {"revision", "workspaceSha256"} and isinstance(r["after"], dict)
            and set(r["after"]) == {"revision"} and r["after"]["revision"] == r["before"]["revision"] + 1): raise bad()


def transition(old, new, adoption):
    """A normal save keeps the section exactly as it was; an adoption save appends exactly its own record."""
    before, after = old.get(SECTION), new.get(SECTION)
    if adoption is None:
        if before != after: raise ValueError(SECTION + ": adoption records are immutable and only an adoption adds one")
    elif after != (before or []) + [adoption["record"]]:
        raise ValueError(SECTION + ": an adoption appends exactly its own record")


def insert(connection, adoption, state, revision):
    """Same transaction as the workspace CAS (Store.save). Tables are created on first use only."""
    record = adoption["record"]
    if record["after"]["revision"] != revision: raise ValueError("adoption revision mismatch")
    connection.execute(f"CREATE TABLE IF NOT EXISTS {ADOPTIONS} (idempotency_key TEXT PRIMARY KEY, request_sha256 TEXT NOT NULL, "
                       "record TEXT NOT NULL, after_revision INTEGER NOT NULL, after_workspace_sha256 TEXT NOT NULL, created_at TEXT NOT NULL)")
    connection.execute(f"CREATE TABLE IF NOT EXISTS {EVIDENCE} (idempotency_key TEXT NOT NULL, role TEXT NOT NULL, sha256 TEXT NOT NULL, "
                       "body BLOB NOT NULL, PRIMARY KEY(idempotency_key, role))")
    connection.execute(f"INSERT INTO {ADOPTIONS} VALUES (?,?,?,?,?,?)", (record["idempotencyKey"], record["requestSha256"],
                       json.dumps(record, ensure_ascii=False, allow_nan=False), revision, sq.digest(state), record["adoptedAt"]))
    for role, raw in adoption["files"].items():
        connection.execute(f"INSERT INTO {EVIDENCE} VALUES (?,?,?,?)", (record["idempotencyKey"], role, sha(raw), raw))
    _fault("before-commit")


def _tables(connection):
    return {n for n, in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?)", (ADOPTIONS, EVIDENCE))}


def stored(connection):
    """{key: {"record", "afterRevision", "afterWorkspaceSha256", "files": {role: bytes}, "damaged": [role]}}; empty if never
    adopted. A row whose bytes no longer match its stored SHA-256 is not handed out as a file; its role is listed in
    `damaged` so every reader can say so instead of treating the evidence as never stored."""
    if _tables(connection) != {ADOPTIONS, EVIDENCE}: return {}
    out = {}
    for key, record, rev, wsha in connection.execute(f"SELECT idempotency_key, record, after_revision, after_workspace_sha256 FROM {ADOPTIONS}"):
        out[key] = {"record": json.loads(record), "afterRevision": rev, "afterWorkspaceSha256": wsha, "files": {}, "damaged": []}
    for key, role, h, body in connection.execute(f"SELECT idempotency_key, role, sha256, body FROM {EVIDENCE}"):
        body = bytes(body)
        if key not in out: continue
        if sha(body) == h: out[key]["files"][role] = body
        else: out[key]["damaged"].append(role)
    for row in out.values(): row["damaged"].sort()
    return out


# ---- adoption -----------------------------------------------------------------------------------------------------

def _note(record, snapshot):
    return (f"Adopted from interpretation snapshot {snapshot['id']} {snapshot['version']} (digest {snapshot['digest']}), endpoint "
            f"{record['endpoint']['nativeNodeId']} {record['endpoint']['tagPath']}, by adoption {record['idempotencyKey']}. "
            "Its evidence travels in the interpretation-evidence manifest; this note is not a manual review.")


def plan_adoption(state, revision, key, request_sha, files, wire, d):
    """(new workspace, record) or Refused. The live workspace must be the one the plan pins."""
    plan = d["conversion-plan"]; pw = plan["body"]["workspace"]
    if not (isinstance(state, dict) and state.get("workspaceVersion") == "2.0.0"): raise Refused("adoption.workspace-version", "2.0 workspace required")
    if (pw["revision"], pw["sha256"]) != (revision, sq.digest(state)):
        raise Refused("adoption.workspace-changed", f"the plan pins revision {pw['revision']}; the workspace is at {revision} with another SHA-256")
    taken = {(g["kind"], g["id"]) for r in state.get(SECTION, []) for g in r["generated"]}
    new = copy.deepcopy(state)
    for k, kind, section in WIRE:
        doc = d["wire"][k]
        if (kind, doc["id"]) in taken: raise Refused("adoption.already-adopted", kind + ":" + doc["id"])
        rows = new[section]; get = (lambda x: x["definition"]) if section == "sources" else (lambda x: x)
        found = [i for i, x in enumerate(rows) if get(x)["id"] == doc["id"]]
        # The plan's oracle ran on the pinned workspace: the documents adopted must be exactly the ones it holds.
        if len(found) != 1 or get(rows[found[0]]) != doc: raise Refused("adoption.wire-not-in-workspace", kind + ":" + doc["id"])
        if section == "sources": rows[found[0]] = dict(rows[found[0]], definition=copy.deepcopy(doc))
        else: rows[found[0]] = copy.deepcopy(doc)
    s = d["snapshot"]; src = d["wire"]["sourceDefinition"]; gc = d["generation-contract"]["body"]
    record = {"recordVersion": RECORD_VERSION, "storage": STORAGE, "idempotencyKey": key, "requestSha256": request_sha,
              "adoptedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "plan": pin(plan, files["conversion-plan"]), "assessment": pin(d["assessment"], files["assessment"]),
              "decisions": [pin(x, files[f"decision-{i}"]) for i, x in enumerate(d["decisions"], 1)],
              "semanticContext": pin(d["semantic-context"], files["semantic-context"]),
              "generationContract": pin(d["generation-contract"], files["generation-contract"]),
              "mimir": {r: pin(d[r], files[r]) for r, _ in MIMIR_ROLES},
              "inputManifest": {"sha256": sha(files["input-manifest"]), "artifactId": d["inputManifest"]["artifactId"],
                                "sourceSha256": d["inputManifest"]["sha256"], "sizeBytes": d["inputManifest"]["sizeBytes"]},
              "oracleResult": {"sha256": sha(files["oracle-result"])},
              "endpoint": {"nativeNodeId": gc["endpoint"]["nativeNodeId"], "tagPath": src["access"]["tagPath"]},
              "generated": [{"kind": kind, "id": d["wire"][k]["id"], "version": d["wire"][k]["version"], "sha256": sha(wire[k])} for k, kind, _ in WIRE],
              "mappingId": gc["targets"]["mappingId"],
              "before": {"revision": revision, "workspaceSha256": sq.digest(state)}, "after": {"revision": revision + 1}}
    row = next(x for x in new["sources"] if x["definition"]["id"] == src["id"])
    row["note"] = _note(record, s)
    new[SECTION] = list(new.get(SECTION, [])) + [record]
    return new, record


def _current(store):
    with store.connect() as c:
        revision, body = c.execute("SELECT revision, body FROM workspace WHERE id=1").fetchone()
        return revision, json.loads(body), stored(c)


def receipt_path(store, key): return store.path.resolve().with_suffix(".adoptions")/(key + ".json")


def result(store, key):
    """The adoption's result, regenerated from the stored record; writes the receipt file if it is missing or differs.
    Used for D0 records and for the 2.0.0 records of D3a-2 (interpretation_adoption_216.adopt); `storage` is the record's."""
    with store.connect() as c: row = stored(c).get(key)
    if row is None: raise Refused("adoption.missing", key)
    if row["damaged"]: raise Refused("adoption.evidence-damaged", ", ".join(row["damaged"]))
    record = row["record"]
    body = {"kind": "interpretation-adoption-receipt", "storage": record["storage"], "record": record,
            "after": {"revision": row["afterRevision"], "workspaceSha256": row["afterWorkspaceSha256"]},
            "evidence": {r: sha(b) for r, b in sorted(row["files"].items())}}
    raw = (json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path = receipt_path(store, key)
    if not path.is_file() or path.read_bytes() != raw:
        path.parent.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix(".tmp"); tmp.write_bytes(raw); tmp.replace(path)
    _fault("after-receipt")
    return {"kind": "interpretation-adoption", "storage": record["storage"], "idempotencyKey": key, "revision": row["afterRevision"],
            "workspaceSha256": row["afterWorkspaceSha256"], "record": record, "receiptSha256": sha(raw), "execution": "excluded"}


def adopt(store, request, Conflict):
    key, revision, files, wire = parse_request(request)
    request_sha = request_sha256(files, wire)
    current, state, done = _current(store)
    mine = [r for r in state.get(SECTION, []) if r["idempotencyKey"] == key]
    if mine:
        if mine[0]["requestSha256"] != request_sha: raise Conflict("Idempotency key already used for a different adoption request")
        return result(store, key)
    if revision != current: raise Conflict("The workspace changed; reload it and adopt again")
    d = check(files, wire)
    new, record = plan_adoption(state, current, key, request_sha, files, wire, d)
    store.save(revision, new, adoption={"record": record, "files": files})
    _fault("after-commit")
    return result(store, key)


# ---- publication: the forced 2.28.0 manifest ---------------------------------------------------------------------

def adopted_in(state, selected):
    """Adoption records with a generated document (by kind and id) in the selection; decided from the section."""
    keys = {(k[0], k[1]) for k in selected}
    return [r for r in state.get(SECTION, []) if any((g["kind"], g["id"]) in keys for g in r["generated"])]


def carry(state, records, selected, raw, evidence):
    """The interpretation additions for one adoption: [(path, bytes)], proposal entries and the manifest. `raw` maps
    each selected (kind, id, version) to the bytes the bundle carries; `evidence` is stored(connection). A 2.0.0 record
    (D3a-2) goes out as 2.29.0 (interpretation_adoption_216.carry); a D0 record as 2.28.0; never both in one proposal."""
    if any(ia216.is_candidate(r) for r in records): return ia216.carry(records, selected, raw, evidence)
    hashed = {k: sha(b) for k, b in raw.items()}
    if len(records) != 1: raise ValueError("A 2.28.0 proposal carries one interpretation-evidence manifest: select one adoption's documents")
    r = records[0]
    if evidence is None:
        raise ValueError("Adopted interpretation documents travel only in a 2.28.0 proposal with the interpretation-evidence manifest built from the stored adoption record")
    row = evidence.get(r["idempotencyKey"])
    if row is None or row["record"] != r: raise ValueError("Adoption evidence missing or stale; adopt again")
    if row["damaged"]: raise ValueError("Adoption evidence damaged: the stored bytes of " + ", ".join(row["damaged"]) + " no longer match their SHA-256")
    for g in r["generated"]:
        key = (g["kind"], g["id"], g["version"])
        if key not in selected: raise ValueError("Adopted documents travel together: " + g["kind"] + ":" + g["id"] + " is not selected or changed version")
        if hashed[key] != g["sha256"]: raise ValueError("Adopted document changed since adoption: " + g["kind"] + ":" + g["id"])
    files = row["files"]; n = len(r["decisions"]); rs = roles(n)
    if set(files) != set(rs) or any(sha(files[role]) != h for role, h in _expected(r).items()): raise ValueError("Adoption evidence missing or stale; adopt again")
    src = next(x for x in state["sources"] if x["definition"]["id"] == r["generated"][0]["id"])
    out, entries = [], []
    for role, (aid, media, rel) in rs.items():
        data = "data/interp/" + rel
        art = {"kind": "evidence-artifact", "schemaVersion": "1.1.0", "id": aid, "version": "1.0.0", "origin": src["origin"],
               "file": {"path": data, "sha256": sha(files[role]), "mediaType": media}, "capturedAt": r["adoptedAt"], "product": None,
               "scope": [src["definition"]["equipmentInstanceId"]]}
        out += [(data, files[role]), ("evidence/" + aid + ".json", text(art))]
        entries.append({"path": "evidence/" + aid + ".json", "kind": "evidence-artifact", "id": aid, "version": "1.0.0", "sha256": sha(text(art))})
    m = manifest(r, files, state)
    out.append((MANIFEST_PATH, text(m)))
    entries.append({"path": MANIFEST_PATH, "kind": m["kind"], "id": m["id"], "version": m["version"], "sha256": sha(text(m))})
    return out, entries, m


def _expected(r):
    out = {role: r["mimir"][role]["sha256"] for role, _ in MIMIR_ROLES}
    out.update({"input-manifest": r["inputManifest"]["sha256"], "assessment": r["assessment"]["sha256"], "semantic-context": r["semanticContext"]["sha256"],
                "generation-contract": r["generationContract"]["sha256"], "conversion-plan": r["plan"]["sha256"], "oracle-result": r["oracleResult"]["sha256"]})
    out.update({f"decision-{i}": x["sha256"] for i, x in enumerate(r["decisions"], 1)})
    return out


def manifest(record, files, state):
    """The 2.28.0 interpretation-evidence manifest (contracts/2.28.0/interpretation-evidence.schema.json) of one stored
    adoption, for a submission of `state`."""
    rs = roles(len(record["decisions"]))
    doc = {role: ii.parse(files[role].decode("utf-8")) for role in rs if role not in ("input-manifest", "oracle-result")}
    def ev(role): return {"evidence": {"id": rs[role][0], "version": "1.0.0"}, "sha256": sha(files[role])}
    def dpin(role): return dict(ev(role), document={k: doc[role][k] for k in ("kind", "id", "version", "digest")})
    s, gc, sc, plan = doc["snapshot"], doc["generation-contract"]["body"], doc["semantic-context"]["body"], doc["conversion-plan"]["body"]
    oracle = json.loads(files["oracle-result"]); capture = gc["captureScope"]
    unconfirmed = ([] if capture == "declared-complete" else [f"capture scope is {capture}; no final-value equivalence is claimed"]) + list(sc["unconfirmed"])
    return {"kind": "interpretation-evidence", "schemaVersion": "2.28.0", "id": "interp-adoption-" + record["idempotencyKey"], "version": "1.0.0",
            "mimir": {"contractVersion": s["contractVersion"], **{role: dpin(role) for role, _ in MIMIR_ROLES}},
            "inputManifest": dict(ev("input-manifest"), entries=s["body"]["inputManifest"]),
            "endpoint": gc["endpoint"], "closure": gc["closure"], "captureScope": capture, "transformRule": gc["transform"]["ruleId"],
            "exclusions": gc["exclusions"],
            "editor": {"assessment": dpin("assessment"), "decisions": [dpin(f"decision-{i}") for i in range(1, len(record["decisions"]) + 1)],
                       "semanticContext": dpin("semantic-context"), "generationContract": dpin("generation-contract"), "conversionPlan": dpin("conversion-plan")},
            "equivalence": {"scope": EQUIVALENCE_SCOPE[gc["transform"]["ruleId"]], "caseIds": plan["oracle"]["caseIds"], "oracle": ev("oracle-result"),
                            "oracleSource": f"oracle {oracle['oracle']}, cases file SHA-256 {oracle['casesSha256']}",
                            "harnessVersion": plan["oracle"]["harnessVersion"]},
            "unconfirmed": unconfirmed,
            "targets": {**{k: {x: gc["targets"][k][x] for x in ("id", "version", "sha256")} for k, *_ in WIRE}, "mappingId": gc["targets"]["mappingId"]},
            "planWorkspace": plan["workspace"], "submissionWorkspaceSha256": sq.digest(state)}
