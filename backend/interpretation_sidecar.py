"""P4-F B1: the opt-in interpretation sidecar (fixtures/solution-intake/sidecar-1/RULES.md, sidecar-2/RULES.md, sidecar-4/RULES.md).

The sidecar is a second SQLite file beside the workspace database, `<stem>.interpretations.sqlite3`. Schema version 1
(B1a) holds the Mimir snapshot sets taken in for review, as the bytes received. Schema version 2 (B1b) adds the review
decisions and endpoint assessments about those snapshots, backup and restore, and the explicit migration of a
version 1 file. Schema version 3 (B4a, transfer-1/RULES.md) adds the SI11 review-transfer records between revisions,
whose carried decisions start the later snapshot's chain. Schema version 4 (C4b-1, sidecar-4/RULES.md) adds the
editor documents of stages A to C (semantic contexts, generation contracts, virtual runs) and the wire documents their
checks read; each is checked by its merged checker against what is stored before it is kept, and checked again on every
read. Conversion plans (C4b-2, sidecar-4-plans/RULES.md) are computed here from the stored documents, kept as editor
documents and checked again on every read (stale plans stay listed). Migration takes any earlier version to the current one after a backup named `v<old>-...`. Nothing here touches the workspace database: the workspace is only read, for the provenance recorded at
creation and at each import. The workspace Store never calls this module, so an editor that never starts the feature
never opens, creates or reads the sidecar.

Status opens the file read-only and never creates it. Start creates it all or nothing: a complete file is written
under a temporary name in the same folder and linked to the sidecar path, which fails if a file appeared there.
Every write takes the sidecar's write lock (BEGIN IMMEDIATE) and compares the revision the caller read
(`expectedRevision`); a successful write is recorded under its idempotency key with its reply, so a retry of the
same request returns that reply and a different request under the same key is refused. Stored bytes, sets, decisions,
assessments, recorded requests and restores are immutable: triggers abort any UPDATE or DELETE, except inside a
restore, which replaces the whole content in one transaction while it holds a guard row no other connection sees.

Integrity and review are computed again on every read from the stored bytes. A set, decision chain or assessment that
no longer holds is reported `damaged` and stays listed. The document checks are interpretation_intake's; this module
adds no rule of its own to a document.

A backup is a complete copy made with SQLite's backup API while the write lock is held. A restore copies the backup to
a private file, verifies that copy (schema version, binding, sidecar id, every set and its review, every transfer, editor and
wire document), saves the current
sidecar as a backup, and then replaces the content in one transaction, with the revision set past the current one.
Nothing claims that the workspace database and the sidecar are restored as one pair.
"""
import base64, binascii, hashlib, json, os, re, shutil, sqlite3, tempfile, uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import interpretation_intake as ii
import interpretation_transfer as tr
import interpretation_contracts_23 as c23, interpretation_conversion_plans_216 as cp, interpretation_virtual_runs_210 as v210
import sample_quality

SCHEMA_VERSION = 4
APPLICATION_ID = 0x54595249  # "TYRI": marks the file as a Tyr interpretation sidecar
MAX_FILE = 512 * 1024
KEY = re.compile(r"^[a-z][a-z0-9._-]{0,99}$")
BACKUP = re.compile(r"^(v[1-9][0-9]*-)?r[0-9]+-[0-9a-f]{12}\.sqlite3$")  # one rule for every schema version (C4b-1)
ROLES = (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile"))
TABLES_V1 = (
    "CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), schema_version INTEGER NOT NULL, sidecar_id TEXT NOT NULL,"
    " binding TEXT NOT NULL, revision INTEGER NOT NULL, created_at TEXT NOT NULL, workspace_revision INTEGER NOT NULL,"
    " workspace_sha256 TEXT NOT NULL)",
    "CREATE TABLE blobs (sha256 TEXT PRIMARY KEY, body BLOB NOT NULL)",
    "CREATE TABLE sets (seq INTEGER PRIMARY KEY, snapshot_id TEXT NOT NULL, snapshot_version TEXT NOT NULL,"
    " snapshot_digest TEXT NOT NULL, snapshot_sha256 TEXT NOT NULL REFERENCES blobs(sha256),"
    " bundle_sha256 TEXT NOT NULL REFERENCES blobs(sha256), profile_sha256 TEXT NOT NULL REFERENCES blobs(sha256),"
    " pins TEXT NOT NULL, sidecar_revision INTEGER NOT NULL, workspace_revision INTEGER NOT NULL,"
    " workspace_sha256 TEXT NOT NULL, imported_at TEXT NOT NULL, UNIQUE(snapshot_id, snapshot_version, snapshot_digest))",
    "CREATE TABLE requests (idempotency_key TEXT PRIMARY KEY, request_sha256 TEXT NOT NULL, reply TEXT NOT NULL)",
)
TABLES_V2 = (
    "CREATE TABLE decisions (seq INTEGER PRIMARY KEY, snapshot_digest TEXT NOT NULL, digest TEXT NOT NULL,"
    " previous_digest TEXT NOT NULL, document_sha256 TEXT NOT NULL REFERENCES blobs(sha256),"
    " sidecar_revision INTEGER NOT NULL, UNIQUE(snapshot_digest, previous_digest))",
    "CREATE TABLE assessments (seq INTEGER PRIMARY KEY, snapshot_digest TEXT NOT NULL, digest TEXT NOT NULL,"
    " endpoint TEXT NOT NULL, document_sha256 TEXT NOT NULL REFERENCES blobs(sha256), sidecar_revision INTEGER NOT NULL,"
    " UNIQUE(snapshot_digest, digest))",
    "CREATE TABLE restores (seq INTEGER PRIMARY KEY, sidecar_revision INTEGER NOT NULL, backup TEXT NOT NULL,"
    " saved TEXT NOT NULL, restored_at TEXT NOT NULL)",
    "CREATE TABLE restore_guard (id INTEGER PRIMARY KEY CHECK(id=1))",
)
TABLES_V3 = (
    "CREATE TABLE transfers (seq INTEGER PRIMARY KEY, from_digest TEXT NOT NULL, to_digest TEXT NOT NULL UNIQUE,"
    " digest TEXT NOT NULL, document_sha256 TEXT NOT NULL REFERENCES blobs(sha256), sidecar_revision INTEGER NOT NULL)",
)
TABLES_V4 = (
    "CREATE TABLE wire_documents (seq INTEGER PRIMARY KEY, kind TEXT NOT NULL, id TEXT NOT NULL, version TEXT NOT NULL,"
    " sha256 TEXT NOT NULL REFERENCES blobs(sha256), sidecar_revision INTEGER NOT NULL, UNIQUE(kind, id, version))",
    "CREATE TABLE editor_documents (seq INTEGER PRIMARY KEY, kind TEXT NOT NULL, contract_version TEXT NOT NULL, id TEXT NOT NULL,"
    " version TEXT NOT NULL, digest TEXT NOT NULL, snapshot_digest TEXT, document_sha256 TEXT NOT NULL REFERENCES blobs(sha256),"
    " sidecar_revision INTEGER NOT NULL, UNIQUE(kind, id, version))",
)
IMMUTABLE_V1 = ("blobs", "sets", "requests")
IMMUTABLE_V2 = IMMUTABLE_V1 + ("decisions", "assessments", "restores")
IMMUTABLE_V3 = IMMUTABLE_V2 + ("transfers",)
IMMUTABLE = IMMUTABLE_V3 + ("wire_documents", "editor_documents")
CONTENT = ("blobs", "sets", "requests", "decisions", "assessments", "restores", "transfers", "wire_documents", "editor_documents")  # parents first


def _triggers(tables, guarded):
    when = " WHEN NOT EXISTS (SELECT 1 FROM restore_guard)" if guarded else ""
    return tuple(f"CREATE TRIGGER {t}_immutable_{op.lower()} BEFORE {op} ON {t}{when} BEGIN SELECT RAISE(ABORT, 'immutable'); END"
                 for t in tables for op in ("UPDATE", "DELETE"))


DDL = {1: TABLES_V1 + _triggers(IMMUTABLE_V1, False), 2: TABLES_V1 + TABLES_V2 + _triggers(IMMUTABLE_V2, True),
       3: TABLES_V1 + TABLES_V2 + TABLES_V3 + _triggers(IMMUTABLE_V3, True),
       4: TABLES_V1 + TABLES_V2 + TABLES_V3 + TABLES_V4 + _triggers(IMMUTABLE, True)}
TRIGGERS = {1: IMMUTABLE_V1, 2: IMMUTABLE_V2, 3: IMMUTABLE_V3}
ADDED = {1: TABLES_V2 + TABLES_V3 + TABLES_V4, 2: TABLES_V3 + TABLES_V4, 3: TABLES_V4}


class Refused(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__("Sidecar refused: " + code + (" (" + detail + ")" if detail else "")); self.status = status; self.code = code


def path(db):
    db = Path(db); return db.with_name(db.stem + ".interpretations.sqlite3")


def backups(db):
    db = Path(db); return db.with_name(db.stem + ".interpretations.backups")


def binding(db): return hashlib.sha256(os.path.normcase(str(Path(db).resolve())).encode("utf-8")).hexdigest()


def sha(raw): return hashlib.sha256(raw).hexdigest()


def _now(): return datetime.now(timezone.utc).isoformat()


def _workspace(store):
    with store.connect() as c: revision, body = c.execute("SELECT revision, body FROM workspace WHERE id=1").fetchone()
    return revision, sample_quality.digest(json.loads(body))


def _open(p, mode):
    c = sqlite3.connect(f"{Path(p).resolve().as_uri()}?mode={mode}", uri=True, timeout=10, isolation_level=None)
    c.execute("PRAGMA foreign_keys=ON"); return c


def _meta(c):
    row = c.execute("SELECT schema_version, sidecar_id, binding, revision FROM meta WHERE id=1").fetchone()
    if row is None or type(row[0]) is not int or type(row[3]) is not int: raise sqlite3.DatabaseError("meta")
    return {"schemaVersion": row[0], "sidecarId": row[1], "binding": row[2], "revision": row[3]}


def _inspect(p, bound):
    """(state, meta or None) of the file at p for the workspace binding `bound`. Read-only; never creates the file."""
    if not Path(p).exists(): return "absent", None
    try:
        with closing(_open(p, "ro")) as c:
            if c.execute("PRAGMA integrity_check").fetchone() != ("ok",): return "damaged", None
            if c.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID: return "damaged", None
            meta = _meta(c)
    except sqlite3.Error:
        return "damaged", None
    if meta["schemaVersion"] > SCHEMA_VERSION: return "newer", meta
    if meta["binding"] != bound: return "foreign", meta
    if meta["schemaVersion"] < SCHEMA_VERSION: return "older", meta
    return "ready", meta


def _state(db): return _inspect(path(db), binding(db))


# ---- documents ------------------------------------------------------------------------------------------------------
def _documents(raw):
    """role -> parsed document, in role order; sidecar-1 RULES.md section 4 step 6."""
    docs = {}
    for role, kind in ROLES:
        try: doc = ii.parse(raw[role].decode("utf-8"))
        except UnicodeDecodeError: raise ii.Violation("json.invalid", role)
        if not isinstance(doc, dict) or doc.get("kind") != kind: raise Refused(422, "sidecar.role-mismatch", role)
        docs[role] = doc
    ii.check_pinned(docs["snapshot"], docs["bundle"], docs["profile"])
    return docs


def _pins(docs): return {role: ii._pin(docs[role]) for role, _ in ROLES}


def _blob(c, h):
    found = c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()
    if found is None or sha(bytes(found[0])) != h: raise ValueError("blob " + h)
    return bytes(found[0])


def _doc(c, h): return ii.parse(_blob(c, h).decode("utf-8"))


SET_COLUMNS = "seq, snapshot_digest, snapshot_sha256, bundle_sha256, profile_sha256, pins, sidecar_revision, workspace_revision, workspace_sha256"
BAD = (Refused, ii.Violation, ValueError, KeyError, TypeError, RecursionError, UnicodeDecodeError)


def _set_docs(c, row):
    """The set's three documents, checked again; raises when they no longer hold."""
    raw = {role: _blob(c, h) for role, h in zip(("snapshot", "bundle", "profile"), row[2:5])}
    docs = _documents(raw)
    if _pins(docs) != json.loads(row[5]): raise ValueError("pins")
    return docs


def _chain(c, digest):
    return c.execute("SELECT digest, document_sha256, sidecar_revision FROM decisions WHERE snapshot_digest=? ORDER BY seq", (digest,)).fetchall()


def _assessments(c, digest):
    return c.execute("SELECT digest, endpoint, document_sha256, sidecar_revision FROM assessments WHERE snapshot_digest=? ORDER BY seq", (digest,)).fetchall()


def _review(c, row, docs):
    chain, assessed = _chain(c, row[1]), _assessments(c, row[1])
    if not chain and not assessed: return "ok"
    try:
        if docs is None: return "damaged"
        decisions = [(_doc(c, h), rev) for _, h, rev in chain]
        if [d["digest"] for d, _ in decisions] != [x[0] for x in chain]: return "damaged"
        ii.check_decisions([d for d, _ in decisions], docs["snapshot"])
        for digest, endpoint, h, rev in assessed:
            a = _doc(c, h)
            if a["digest"] != digest or a["body"]["endpoint"]["nodeId"] != endpoint: return "damaged"
            ii.check_assessment(a, docs["snapshot"], docs["profile"], [d for d, r in decisions if r < rev])
        return "ok"
    except BAD:
        return "damaged"


def _set_view(c, row):
    try: docs = _set_docs(c, row)
    except BAD: docs = None
    assessed = _assessments(c, row[1]); last = {endpoint: digest for digest, endpoint, _, _ in assessed}
    return dict(json.loads(row[5]), sidecarRevision=row[6], workspaceRevision=row[7], workspaceSha256=row[8],
                integrity="ok" if docs is not None else "damaged", review=_review(c, row, docs),
                decisions=[{"kind": "review-decision", "digest": d} for d, _, _ in _chain(c, row[1])],
                assessments=[{"digest": d, "endpoint": e, "current": last[e] == d} for d, e, _, _ in assessed])


def _sets(c): return [_set_view(c, row) for row in c.execute(f"SELECT {SET_COLUMNS} FROM sets ORDER BY seq").fetchall()]


def _import_view(view): return {k: view[k] for k in ("snapshot", "bundle", "profile", "sidecarRevision", "workspaceRevision", "workspaceSha256", "integrity")}


def status(db):
    state, meta = _state(db)
    if state in ("absent", "damaged"): return {"state": state}
    if state != "ready": return {"state": state, "schemaVersion": meta["schemaVersion"]}
    folder = backups(db)
    with closing(_open(path(db), "ro")) as c:
        meta = _meta(c)
        return {"state": "ready", "sidecarId": meta["sidecarId"], "schemaVersion": meta["schemaVersion"],
                "revision": meta["revision"], "sets": _sets(c), "editor": _editor_views(c), "wire": _wire_views(c),
                "backups": sorted(p.name for p in folder.iterdir() if BACKUP.fullmatch(p.name)) if folder.is_dir() else []}


# ---- creation ---------------------------------------------------------------------------------------------------------
def _insert_set(c, raw, docs, new, workspace):
    s = _pins(docs)["snapshot"]
    for role, _ in ROLES: c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(raw[role]), raw[role]))
    c.execute("INSERT INTO sets (snapshot_id, snapshot_version, snapshot_digest, snapshot_sha256, bundle_sha256,"
              " profile_sha256, pins, sidecar_revision, workspace_revision, workspace_sha256, imported_at)"
              " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (s["id"], s["version"], s["digest"], sha(raw["snapshot"]), sha(raw["bundle"]), sha(raw["profile"]),
               json.dumps(_pins(docs), sort_keys=True), new, workspace[0], workspace[1], _now()))


def _create(store, version=SCHEMA_VERSION, sets=()):
    """Write a complete sidecar of `version` and link it into place. `sets` (raw role->bytes) is for building version 1
    files in tests; start passes none."""
    db = store.path; target = path(db); workspace = _workspace(store)
    fd, tmp = tempfile.mkstemp(prefix="." + target.name + ".", suffix=".tmp", dir=target.parent); os.close(fd)
    try:
        with closing(sqlite3.connect(tmp, isolation_level=None)) as c:
            c.execute(f"PRAGMA application_id={APPLICATION_ID}"); c.execute("BEGIN")
            for statement in DDL[version]: c.execute(statement)
            c.execute("INSERT INTO meta VALUES (1,?,?,?,?,?,?,?)", (version, uuid.uuid4().hex, binding(db), len(sets), _now(), *workspace))
            for i, raw in enumerate(sets, 1): _insert_set(c, raw, _documents(raw), i, workspace)
            c.execute("COMMIT")
        try: os.link(tmp, target)
        except FileExistsError: pass  # another window started it first; report what is there now
    finally:
        os.unlink(tmp)


def start(store, value):
    if value != {}: raise Refused(422, "sidecar.request", "start takes {}")
    state, _ = _state(store.path)
    if state == "ready": return status(store.path)
    if state != "absent": raise Refused(409, "sidecar." + state)
    _create(store)
    state, _ = _state(store.path)
    if state != "ready": raise Refused(409, "sidecar." + state)
    return status(store.path)


# ---- writes -----------------------------------------------------------------------------------------------------------
def _b64(value, at):
    if not isinstance(value, str): raise Refused(422, "sidecar.request", at)
    try: raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError): raise Refused(422, "sidecar.request", at + ": base64")
    if not 0 < len(raw) <= MAX_FILE: raise Refused(422, "sidecar.request", at + ": size")
    return raw


def _shape(value, keys, keyed=True):
    if not isinstance(value, dict) or set(value) != set(keys): raise Refused(422, "sidecar.request", "keys")
    if not isinstance(value["sidecarId"], str): raise Refused(422, "sidecar.request", "sidecarId")
    if type(value["expectedRevision"]) is not int or value["expectedRevision"] < 0: raise Refused(422, "sidecar.request", "expectedRevision")
    if keyed and (not isinstance(value["idempotencyKey"], str) or not KEY.fullmatch(value["idempotencyKey"])): raise Refused(422, "sidecar.request", "idempotencyKey")


def _ready(db):
    state, meta = _state(db)
    if state != "ready": raise Refused(409, "sidecar." + state)
    return meta


def _write(store, value, request, apply):
    """The common order of a keyed write after state and shape: sidecar id, key, revision, then `apply(c, meta)`
    inside the write lock, which returns the reply and bumps the revision itself when it changes."""
    db = store.path; meta = _ready(db)
    if value["sidecarId"] != meta["sidecarId"]: raise Refused(409, "sidecar.id-mismatch")
    request_sha = sample_quality.digest(request)
    with closing(_open(path(db), "rw")) as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            meta = _meta(c)
            if meta["sidecarId"] != value["sidecarId"]: raise Refused(409, "sidecar.id-mismatch")
            known = c.execute("SELECT request_sha256, reply FROM requests WHERE idempotency_key=?", (value["idempotencyKey"],)).fetchone()
            if known is not None:
                if known[0] != request_sha: raise Refused(409, "sidecar.key-reused")
                c.execute("ROLLBACK"); return json.loads(known[1])
            if value["expectedRevision"] != meta["revision"]: raise Refused(409, "sidecar.stale")
            reply = apply(c, meta)
            c.execute("INSERT INTO requests VALUES (?,?,?)", (value["idempotencyKey"], request_sha, json.dumps(reply, sort_keys=True)))
            _fault("before-commit")
            c.execute("COMMIT")
            _fault("after-commit")
            return reply
        except BaseException:
            if c.in_transaction: c.execute("ROLLBACK")
            raise


def _fault(point): pass  # Test-only process interruption seam ("before-commit", "after-commit"); sidecar-4-plans/RULES.md section 4.


def _bump(c, meta):
    new = meta["revision"] + 1
    c.execute("UPDATE meta SET revision=? WHERE id=1 AND revision=?", (new, meta["revision"])); return new


def import_set(store, value):
    _ready(store.path)
    _shape(value, ("sidecarId", "expectedRevision", "idempotencyKey", "files"))
    files = value["files"]
    if not isinstance(files, dict) or set(files) != {r for r, _ in ROLES}: raise Refused(422, "sidecar.request", "files")
    raw = {role: _b64(files[role], role) for role, _ in ROLES}

    def apply(c, meta):
        try: docs = _documents(raw)
        except ii.Violation as e: raise Refused(422, e.code, str(e))
        s = _pins(docs)["snapshot"]
        found = c.execute(f"SELECT {SET_COLUMNS} FROM sets WHERE snapshot_id=? AND snapshot_version=? AND snapshot_digest=?",
                          (s["id"], s["version"], s["digest"])).fetchone()
        if found is not None: return {"imported": False, "revision": meta["revision"], "set": _import_view(_set_view(c, found))}
        workspace = _workspace(store); new = _bump(c, meta)
        _insert_set(c, raw, docs, new, workspace)
        return {"imported": True, "revision": new, "set": dict(_pins(docs), sidecarRevision=new, workspaceRevision=workspace[0],
                                                               workspaceSha256=workspace[1], integrity="ok")}
    return _write(store, value, {"sidecarId": value["sidecarId"], "expectedRevision": value["expectedRevision"],
                                 "files": {r: sha(raw[r]) for r, _ in ROLES}}, apply)


def _writable_set(c, digest):
    """The stored set a review write goes to, with its documents and stored decisions; refuses a damaged one."""
    row = c.execute(f"SELECT {SET_COLUMNS} FROM sets WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (digest,)).fetchone()
    if row is None: raise Refused(422, "sidecar.set-unknown")
    try: docs = _set_docs(c, row)
    except BAD: raise Refused(409, "sidecar.set-damaged", "integrity")
    if _review(c, row, docs) != "ok": raise Refused(409, "sidecar.set-damaged", "review")
    return row, docs, [_doc(c, h) for _, h, _ in _chain(c, row[1])]


def _review_write(store, value, kind):
    _ready(store.path)
    _shape(value, ("sidecarId", "expectedRevision", "idempotencyKey", "snapshotDigest", "document"))
    if not isinstance(value["snapshotDigest"], str): raise Refused(422, "sidecar.request", "snapshotDigest")
    raw = _b64(value["document"], "document")

    def apply(c, meta):
        row, docs, decisions = _writable_set(c, value["snapshotDigest"])
        try:
            try: doc = ii.parse(raw.decode("utf-8"))
            except UnicodeDecodeError: raise ii.Violation("json.invalid", "document")
            if not isinstance(doc, dict) or doc.get("kind") != kind: raise Refused(422, "sidecar.role-mismatch", "document")
        except ii.Violation as e: raise Refused(422, e.code, str(e))
        return _append(c, meta, row, docs, decisions, raw, doc, kind)
    return _write(store, value, {"op": kind, "sidecarId": value["sidecarId"], "expectedRevision": value["expectedRevision"],
                                 "snapshotDigest": value["snapshotDigest"], "document": sha(raw)}, apply)


def _append(c, meta, row, docs, decisions, raw, doc, kind):
    """Check one review document against the set and the stored decisions, then store it (one revision)."""
    try:
        if kind == "review-decision": ii.check_decisions(decisions + [doc], docs["snapshot"])
        else: ii.check_assessment(doc, docs["snapshot"], docs["profile"], decisions)
    except ii.Violation as e: raise Refused(422, e.code, str(e))
    pin = ii._pin(doc)
    if kind == "endpoint-assessment" and c.execute("SELECT 1 FROM assessments WHERE snapshot_digest=? AND digest=?", (row[1], doc["digest"])).fetchone():
        return {"stored": False, "revision": meta["revision"], "snapshotDigest": row[1], "document": pin}
    new = _bump(c, meta)
    c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(raw), raw))
    if kind == "review-decision":
        c.execute("INSERT INTO decisions (snapshot_digest, digest, previous_digest, document_sha256, sidecar_revision) VALUES (?,?,?,?,?)",
                  (row[1], doc["digest"], doc["body"]["previousDecisionDigest"] or "", sha(raw), new))
        return {"revision": new, "snapshotDigest": row[1], "document": pin}
    c.execute("INSERT INTO assessments (snapshot_digest, digest, endpoint, document_sha256, sidecar_revision) VALUES (?,?,?,?,?)",
              (row[1], doc["digest"], doc["body"]["endpoint"]["nodeId"], sha(raw), new))
    return {"stored": True, "revision": new, "snapshotDigest": row[1], "document": pin}


JUDGE_KEYS = {"sidecarId", "expectedRevision", "idempotencyKey", "snapshotDigest", "target", "decision", "reviewer", "reason", "evidenceRefs"}


def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def judge(store, value):
    """A review decision composed by Tyr from the reviewer's input (fixtures/solution-intake/review-1/RULES.md section 1)."""
    _ready(store.path)
    if not isinstance(value, dict) or not (JUDGE_KEYS <= set(value) <= JUDGE_KEYS | {"proposedCorrection"}):
        raise Refused(422, "sidecar.request", "keys")
    _shape({k: value[k] for k in ("sidecarId", "expectedRevision", "idempotencyKey")}, ("sidecarId", "expectedRevision", "idempotencyKey"))
    t = value["target"]
    if not all(isinstance(value[k], str) for k in ("snapshotDigest", "reviewer", "reason", "decision")) \
            or not isinstance(t, dict) or set(t) != {"type", "id"} or not all(isinstance(x, str) for x in t.values()) \
            or not isinstance(value["evidenceRefs"], list) or not all(isinstance(x, str) for x in value["evidenceRefs"]):
        raise Refused(422, "sidecar.request", "fields")
    at = now(); request = {k: v for k, v in value.items() if k != "idempotencyKey"}

    def apply(c, meta):
        row, docs, decisions = _writable_set(c, value["snapshotDigest"])
        body = {"snapshotRef": ii._pin(docs["snapshot"]), "target": t, "decision": value["decision"],
                "evidenceBasis": "declared-by-reviewer", "reviewer": value["reviewer"], "reason": value["reason"], "decidedAt": at,
                "previousDecisionDigest": decisions[-1]["digest"] if decisions else None, "evidenceRefs": value["evidenceRefs"]}
        if "proposedCorrection" in value: body["proposedCorrection"] = value["proposedCorrection"]
        doc = {"kind": "review-decision", "contractVersion": "2.0.0", "id": f"tyr/review/{row[1][:12]}/{len(decisions) + 1:04d}",
               "version": "1.0.0", "body": body}
        try: doc["digest"] = ii.digest(doc)
        except ii.Violation as e: raise Refused(422, e.code, str(e))
        raw = json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return _append(c, meta, row, docs, decisions, raw, doc, "review-decision")
    return _write(store, value, dict(request, op="judge"), apply)


def decision(store, value): return _review_write(store, value, "review-decision")


def assessment(store, value): return _review_write(store, value, "endpoint-assessment")


# ---- revision transfers (transfer-1/RULES.md) -------------------------------------------------------------------------
TRANSFER_COLUMNS = "seq, from_digest, to_digest, digest, document_sha256, sidecar_revision"
DECLARATION = {"sourceContinuity", "mappings", "retired"}


def _set_row(c, digest):
    return c.execute(f"SELECT {SET_COLUMNS} FROM sets WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (digest,)).fetchone()


def _inputs(c, row, before=None):
    """A set's stored decisions and assessments in order, only those stored before revision `before` when given."""
    keep = lambda rev: before is None or rev < before
    return ([_doc(c, h) for _, h, rev in _chain(c, row[1]) if keep(rev)],
            [_doc(c, h) for _, _, h, rev in _assessments(c, row[1]) if keep(rev)])


def _verdicts(record):
    return [{"kind": r["document"]["kind"], "id": r["document"]["id"], "verdict": r["verdict"], "target": r["target"],
             "reasons": [x["code"] for x in r["reasons"]]} for r in record["body"]["verdicts"]]


def _transfer_view(c, row):
    """What the stored record says, and whether it is still what the rules compute from both stored sets."""
    _, src, dst, digest, h, rev = row
    found = c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()
    try: doc = ii.parse(bytes(found[0]).decode("utf-8"))  # read even when damaged: the view lists what the record says
    except BAD + (TypeError,): doc = None
    integrity = "damaged"
    if isinstance(doc, dict) and doc.get("digest") == digest and sha(bytes(found[0])) == h:
        try:
            r1, r2 = _set_row(c, src), _set_row(c, dst); x1, x2 = _set_docs(c, r1), _set_docs(c, r2)
            d1, a1 = _inputs(c, r1, rev)
            copies = [_doc(c, h2) for _, h2, rev2 in _chain(c, dst) if rev2 == rev]
            tr.check_transfer(doc, x1["snapshot"], x1["bundle"], x1["profile"], x2["snapshot"], x2["bundle"], x2["profile"], d1, a1, [], copies)
            integrity = "ok"
        except BAD: pass
    if not isinstance(doc, dict) or not isinstance(doc.get("body"), dict): return {"transfer": None, "from": None, "to": None, "sidecarRevision": rev, "integrity": "damaged",
                                          "carried": [], "verdicts": [], "reReview": []}
    b = doc["body"]; verdicts = _verdicts(doc)
    return {"transfer": ii._pin(doc), "from": b["from"]["snapshot"], "to": b["to"]["snapshot"], "sidecarRevision": rev, "integrity": integrity,
            "carried": b["carried"], "verdicts": verdicts,
            "reReview": [dict(v, target={"type": v["target"]["type"], "toId": v["target"]["toId"]}) for v in verdicts
                         if v["verdict"] not in ("carried", "reusable")]}


def transfer(store, value):
    _ready(store.path)
    _shape(value, ("sidecarId", "expectedRevision", "idempotencyKey", "fromDigest", "toDigest", "declaration"))
    src, dst, declaration = value["fromDigest"], value["toDigest"], value["declaration"]
    if not isinstance(src, str) or not isinstance(dst, str) or src == dst or not isinstance(declaration, dict) \
            or set(declaration) != DECLARATION or not isinstance(declaration["mappings"], list) or not isinstance(declaration["retired"], list):
        raise Refused(422, "sidecar.request", "fields")

    def apply(c, meta):
        r1, r2 = _set_row(c, src), _set_row(c, dst)
        if r1 is None or r2 is None: raise Refused(422, "sidecar.set-unknown")
        sides = []
        for row in (r1, r2):
            try: docs = _set_docs(c, row)
            except BAD: raise Refused(409, "sidecar.set-damaged", "integrity")
            if _review(c, row, docs) != "ok": raise Refused(409, "sidecar.set-damaged", "review")
            sides.append(docs)
        if c.execute("SELECT 1 FROM transfers WHERE to_digest=?", (dst,)).fetchone(): raise Refused(409, "sidecar.transfer-exists")
        if _chain(c, dst): raise Refused(409, "sidecar.transfer-target-reviewed")
        (x1, x2), (d1, a1) = sides, _inputs(c, r1)
        args = (x1["snapshot"], x1["bundle"], x1["profile"], x2["snapshot"], x2["bundle"], x2["profile"], d1, a1, [])
        try:
            body, copies = tr.transfer(*args, dict(declaration, workspace=None))
            doc = tr.document(f"tyr/transfer/{src[:12]}-{dst[:12]}", body)
            tr.check_transfer(doc, *args, copies)
        except ii.Violation as e: raise Refused(422, e.code, str(e))
        except (KeyError, TypeError, AttributeError, IndexError) as e: raise Refused(422, "sidecar.request", "declaration " + type(e).__name__)
        new = _bump(c, meta); raw = json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8")
        c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(raw), raw))
        c.execute("INSERT INTO transfers (from_digest, to_digest, digest, document_sha256, sidecar_revision) VALUES (?,?,?,?,?)",
                  (src, dst, doc["digest"], sha(raw), new))
        for copy in copies:
            body = json.dumps(copy, ensure_ascii=False, sort_keys=True).encode("utf-8")
            c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(body), body))
            c.execute("INSERT INTO decisions (snapshot_digest, digest, previous_digest, document_sha256, sidecar_revision) VALUES (?,?,?,?,?)",
                      (dst, copy["digest"], copy["body"]["previousDecisionDigest"] or "", sha(body), new))
        return {"revision": new, "transfer": ii._pin(doc), "carried": doc["body"]["carried"], "verdicts": _verdicts(doc)}
    return _write(store, value, dict({k: v for k, v in value.items() if k != "idempotencyKey"}, op="transfer"), apply)



def transfers(store, value):
    db = store.path; _ready(db)
    if not isinstance(value, dict) or set(value) != {"snapshotDigest"} or not isinstance(value["snapshotDigest"], str):
        raise Refused(422, "sidecar.request", "keys")
    d = value["snapshotDigest"]
    with closing(_open(path(db), "ro")) as c:
        if _set_row(c, d) is None: raise Refused(422, "sidecar.set-unknown")
        incoming = c.execute(f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE to_digest=?", (d,)).fetchone()
        return {"snapshotDigest": d, "incoming": _transfer_view(c, incoming) if incoming else None,
                "outgoing": [_transfer_view(c, row) for row in c.execute(f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE from_digest=? ORDER BY seq", (d,)).fetchall()]}


def _key_groups(snapshot):
    """(namespace, nativeId) -> the nodes holding it, sorted by nodeId."""
    groups = {}
    for n in snapshot["body"]["nativeNodes"]: groups.setdefault((n["namespace"], n["nativeId"]), []).append({"nodeId": n["nodeId"], "kind": n["kind"]})
    return {k: sorted(v, key=lambda x: x["nodeId"]) for k, v in groups.items()}


def revision(store, value):
    """fixtures/solution-intake/revision-screen-1/RULES.md section 1: read only, before any transfer."""
    db = store.path; _ready(db)
    if not isinstance(value, dict) or set(value) != {"fromDigest", "toDigest"} or not all(isinstance(v, str) for v in value.values()) \
            or value["fromDigest"] == value["toDigest"]:
        raise Refused(422, "sidecar.request", "keys")
    src, dst = value["fromDigest"], value["toDigest"]
    with closing(_open(path(db), "ro")) as c:
        r1, r2 = _set_row(c, src), _set_row(c, dst)
        if r1 is None or r2 is None: raise Refused(422, "sidecar.set-unknown")
        sides = []
        for row in (r1, r2):
            try: sides.append(_set_docs(c, row))
            except BAD: raise Refused(409, "sidecar.set-damaged", "integrity")
        blocked = None
        if any(_review(c, row, docs) != "ok" for row, docs in zip((r1, r2), sides)): blocked = "sidecar.set-damaged"
        elif c.execute("SELECT 1 FROM transfers WHERE to_digest=?", (dst,)).fetchone(): blocked = "sidecar.transfer-exists"
        elif _chain(c, dst): blocked = "sidecar.transfer-target-reviewed"
        stored = c.execute(f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE from_digest=? AND to_digest=?", (src, dst)).fetchone()
        view = _transfer_view(c, stored) if stored else None
    k1, k2 = _key_groups(sides[0]["snapshot"]), _key_groups(sides[1]["snapshot"])
    only = lambda a, b: [{"namespace": k[0], "nativeId": k[1], "nodes": a[k]} for k in sorted(set(a) - set(b))]
    return {"from": ii._pin(sides[0]["snapshot"]), "to": ii._pin(sides[1]["snapshot"]), "onlyInFrom": only(k1, k2), "onlyInTo": only(k2, k1),
            "transfer": view, "blocked": blocked}


# ---- editor documents (schema version 4, sidecar-4/RULES.md) --------------------------------------------------------
EDITOR_KINDS = {"semantic-context": ("2.3.0",), "generation-contract": tuple(cp.CHECKERS), v210.KIND: tuple(cp.RUNS)}
MAX_WIRE = 32
EDITOR_COLUMNS = "seq, kind, contract_version, id, version, digest, snapshot_digest, document_sha256, sidecar_revision"


def _wire_rows(c): return c.execute("SELECT kind, id, version, sha256 FROM wire_documents ORDER BY kind, id, version").fetchall()


def _stored_wire(c):
    """(kind, id, version) -> bytes of every stored wire document; raises ValueError when one is damaged."""
    return {(k, i, v): _blob(c, h) for k, i, v, h in _wire_rows(c)}


def _wire_views(c):
    out = []
    for k, i, v, h in _wire_rows(c):
        try: _blob(c, h); ok = "ok"
        except ValueError: ok = "damaged"
        out.append({"kind": k, "id": i, "version": v, "sha256": h, "integrity": ok})
    return out


def _editor_pin(doc): return {k: doc[k] for k in ("kind", "contractVersion", "id", "version", "digest")}


def _editor_doc(c, row):
    """The stored editor document of a row, checked against what the row recorded; raises ValueError when it no longer holds."""
    doc = _doc(c, row[7])
    if not isinstance(doc, dict) or [doc.get(k) for k in ("kind", "contractVersion", "id", "version", "digest")] != list(row[1:6]) \
            or ii.digest(doc) != row[5]:
        raise ValueError("editor document " + row[3])
    return doc


def _stored_editor(c, kind, pin):
    """The stored document of `kind` the pin names (id, version and digest), or None."""
    row = c.execute(f"SELECT {EDITOR_COLUMNS} FROM editor_documents WHERE kind=? AND id=? AND version=?", (kind, pin.get("id"), pin.get("version"))).fetchone()
    if row is None or row[5] != pin.get("digest"): return None
    return _editor_doc(c, row)


def _context_chain(c, context):
    """The earlier contexts the context's previousContextRef names, newest first, every one stored."""
    chain, ref = [], context["body"].get("previousContextRef")
    while ref is not None:
        prev = _stored_editor(c, "semantic-context", ref)
        if prev is None: raise Refused(422, "sidecar.context-unknown", str(ref.get("id")))
        chain.append(prev); ref = prev["body"].get("previousContextRef")
        if len(chain) > 64: raise Refused(422, "sidecar.context-unknown", "chain too long")
    return chain


def _editor_check(c, doc, wire):
    """Section 2 steps 9 and 10 for one editor document with the wire documents `wire`. Returns its snapshot digest."""
    kind = doc["kind"]
    if kind == cp.KIND: return _plan_check(c, doc)
    if kind == "semantic-context":
        c23.check_semantic_context_23(doc, wire, _context_chain(c, doc)); return None
    if kind == "generation-contract":
        b = doc["body"]; digest = b["snapshotRef"]["digest"]
        row, docs, decisions = _writable_set(c, digest)
        context = _stored_editor(c, "semantic-context", b["semanticContextRef"])
        if context is None: raise Refused(422, "sidecar.context-unknown", b["semanticContextRef"].get("id"))
        cp.CHECKERS[doc["contractVersion"]](doc, docs["snapshot"], docs["bundle"], docs["profile"], decisions, context, wire, _context_chain(c, context))
        return digest
    contract = _stored_editor(c, "generation-contract", doc["body"]["contract"])
    if contract is None or _editor_pin(contract) != doc["body"]["contract"]: raise Refused(422, "sidecar.contract-unknown")
    cp.RUNS[doc["contractVersion"]](doc, contract, wire)
    return contract["body"]["snapshotRef"]["digest"]


def _editor_views(c, checked=True):
    out = []
    for row in c.execute(f"SELECT {EDITOR_COLUMNS} FROM editor_documents ORDER BY seq").fetchall():
        view = {"document": dict(zip(("kind", "contractVersion", "id", "version", "digest"), row[1:6])), "snapshotDigest": row[6], "sidecarRevision": row[8]}
        try: doc = _editor_doc(c, row); view["integrity"] = "ok"
        except BAD: doc = None; view["integrity"] = "damaged"
        if checked:
            if doc is None: view["check"] = "sidecar.input-damaged"
            else:
                try: _editor_check(c, doc, _stored_wire(c)); view["check"] = "ok"
                except Refused as e: view["check"] = "sidecar.input-damaged" if e.code == "sidecar.set-damaged" else e.code
                except ii.Violation as e: view["check"] = e.code
                except BAD: view["check"] = "sidecar.input-damaged"
        out.append(view)
    return out


def _parse_json(raw, at):
    try: return ii.parse(raw.decode("utf-8"))
    except UnicodeDecodeError: raise ii.Violation("json.invalid", at)


def editor_document(store, value):
    _ready(store.path)
    _shape(value, ("sidecarId", "expectedRevision", "idempotencyKey", "document", "wire"))
    raw = _b64(value["document"], "document")
    if not isinstance(value["wire"], list) or len(value["wire"]) > MAX_WIRE: raise Refused(422, "sidecar.request", "wire")
    wires = [_b64(w, f"wire[{i}]") for i, w in enumerate(value["wire"])]

    def apply(c, meta):
        try:
            stored = {(k, i, v): h for k, i, v, h in _wire_rows(c)}; new = {}
            for i, w in enumerate(wires):
                d = _parse_json(w, f"wire[{i}]")
                if not isinstance(d, dict) or not all(isinstance(d.get(k), str) for k in ("kind", "id", "version")): raise Refused(422, "sidecar.wire-invalid", f"wire[{i}]")
                key = (d["kind"], d["id"], d["version"])
                if new.get(key, sha(w)) != sha(w) or stored.get(key, sha(w)) != sha(w): raise Refused(409, "sidecar.wire-conflict", "/".join(key))
                if key not in stored: new[key] = sha(w)
            doc = _parse_json(raw, "document")
            if not isinstance(doc, dict) or doc.get("contractVersion") not in EDITOR_KINDS.get(doc.get("kind"), ()): raise Refused(422, "sidecar.role-mismatch", "document")
            row = c.execute("SELECT digest FROM editor_documents WHERE kind=? AND id=? AND version=?", (doc["kind"], doc.get("id"), doc.get("version"))).fetchone()
            if row is not None:
                if row[0] != doc.get("digest"): raise Refused(409, "sidecar.document-conflict", str(doc.get("id")))
                return {"stored": False, "revision": meta["revision"], "document": _editor_pin(doc)}
            wire = dict(_stored_wire(c)); wire.update({k: next(w for w in wires if sha(w) == h) for k, h in new.items()})
            snapshot = _editor_check(c, doc, wire)
        except ii.Violation as e: raise Refused(422, e.code, str(e))
        except ValueError: raise Refused(409, "sidecar.input-damaged")
        rev = _bump(c, meta)
        for key, h in sorted(new.items()):
            body = wire[key]; c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (h, body))
            c.execute("INSERT INTO wire_documents (kind, id, version, sha256, sidecar_revision) VALUES (?,?,?,?,?)", (*key, h, rev))
        c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(raw), raw))
        c.execute("INSERT INTO editor_documents (kind, contract_version, id, version, digest, snapshot_digest, document_sha256, sidecar_revision)"
                  " VALUES (?,?,?,?,?,?,?,?)", (doc["kind"], doc["contractVersion"], doc["id"], doc["version"], doc["digest"], snapshot, sha(raw), rev))
        return {"stored": True, "revision": rev, "document": _editor_pin(doc),
                "wire": [{"kind": k, "id": i, "version": v, "sha256": h} for (k, i, v), h in sorted(new.items())]}
    return _write(store, value, {"op": "editor", "sidecarId": value["sidecarId"], "expectedRevision": value["expectedRevision"],
                                 "document": sha(raw), "wire": [sha(w) for w in wires]}, apply)


# ---- conversion plans (schema version 4, sidecar-4-plans/RULES.md) --------------------------------------------------
PLAN_KEYS = ("sidecarId", "expectedRevision", "idempotencyKey", "planId", "subject", "run")
PLAN_ID = re.compile(r"^[a-z][a-z0-9._/-]*$")


def _is_pin(p): return isinstance(p, dict) and set(p) == set(cp.PIN_KEYS) and all(isinstance(p[k], str) for k in cp.PIN_KEYS)


def _plan_inputs(c, contract):
    """The inputs of a plan about a stored contract (RULES.md section 1): what the contract's own check reads, as stored now."""
    b = contract["body"]
    _, docs, decisions = _writable_set(c, b["snapshotRef"]["digest"])
    context = _stored_editor(c, "semantic-context", b["semanticContextRef"])
    if context is None: raise Refused(422, "sidecar.context-unknown", b["semanticContextRef"].get("id"))
    return {"inputs": {"snapshot": docs["snapshot"], "bundle": docs["bundle"], "profile": docs["profile"], "decisions": decisions,
                       "context": context, "chain": _context_chain(c, context)}, "wire": _stored_wire(c)}


def _plan_parts(c, subject_pin, run_pin):
    """The stored subject and run the pins name (contract version included); Refused when one is not stored."""
    subject = _stored_editor(c, "generation-contract", subject_pin)
    if subject is None or _editor_pin(subject) != subject_pin: raise Refused(422, "sidecar.contract-unknown", str(subject_pin.get("id")))
    if run_pin is None: return subject, None
    run = _stored_editor(c, v210.KIND, run_pin)
    if run is None or _editor_pin(run) != run_pin: raise Refused(422, "sidecar.run-unknown", str(run_pin.get("id")))
    return subject, run


def _plan_check(c, doc):
    """RULES.md section 3: the conversion plan check of a stored plan against what is stored now. Returns the subject's snapshot digest."""
    b = doc["body"]
    try: subject, run = _plan_parts(c, b["subject"], b["run"])
    except Refused: raise ValueError("plan input")  # stored rows are immutable: a pin that no longer resolves is damage
    cp.check(doc, subject, _plan_inputs(c, subject), run)
    return subject["body"]["snapshotRef"]["digest"]


def plan(store, value):
    _ready(store.path)
    _shape(value, PLAN_KEYS)
    pid = value["planId"]
    if not isinstance(pid, str) or len(pid) > 200 or not PLAN_ID.fullmatch(pid): raise Refused(422, "sidecar.request", "planId")
    if not _is_pin(value["subject"]): raise Refused(422, "sidecar.request", "subject")
    if value["run"] is not None and not _is_pin(value["run"]): raise Refused(422, "sidecar.request", "run")

    def apply(c, meta):
        if value["subject"]["kind"] != "generation-contract" or (value["run"] is not None and value["run"]["kind"] != v210.KIND):
            raise Refused(422, "sidecar.role-mismatch", "subject or run")
        try:
            subject, run = _plan_parts(c, value["subject"], value["run"])
            doc = cp.build(pid, subject, _plan_inputs(c, subject), run)
        except ii.Violation as e: raise Refused(422, e.code, str(e))
        except ValueError: raise Refused(409, "sidecar.input-damaged")
        out = {"document": _editor_pin(doc), "status": doc["body"]["status"], "blockers": doc["body"]["blockers"]}
        row = c.execute("SELECT digest FROM editor_documents WHERE kind=? AND id=? AND version=?", (cp.KIND, doc["id"], doc["version"])).fetchone()
        if row is not None:
            if row[0] != doc["digest"]: raise Refused(409, "sidecar.document-conflict", doc["id"])
            return {"stored": False, "revision": meta["revision"], **out}
        raw = ii.jcs(doc).encode("utf-8"); rev = _bump(c, meta)
        c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(raw), raw))
        c.execute("INSERT INTO editor_documents (kind, contract_version, id, version, digest, snapshot_digest, document_sha256, sidecar_revision)"
                  " VALUES (?,?,?,?,?,?,?,?)", (doc["kind"], doc["contractVersion"], doc["id"], doc["version"], doc["digest"],
                                                subject["body"]["snapshotRef"]["digest"], sha(raw), rev))
        return {"stored": True, "revision": rev, **out}
    return _write(store, value, {"op": "plan", **{k: value[k] for k in PLAN_KEYS if k != "idempotencyKey"}}, apply)


# ---- backup, restore, migration -----------------------------------------------------------------------------------------
def _copy(source, folder, name):
    """A complete copy of the committed content of the sidecar file `source`, read on its own read-only connection
    (the caller holds the write lock, which lets readers in), written under a temporary name and moved into place."""
    folder.mkdir(exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".", suffix=".tmp", dir=folder); os.close(fd)
    try:
        with closing(_open(source, "ro")) as c, closing(sqlite3.connect(tmp)) as d: c.backup(d)
        os.replace(tmp, folder/name)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return name


def _name(prefix, revision): return f"{prefix}r{revision}-{uuid.uuid4().hex[:12]}.sqlite3"


def backup(store, value):
    db = store.path; meta = _ready(db)
    _shape(value, ("sidecarId", "expectedRevision"), keyed=False)
    if value["sidecarId"] != meta["sidecarId"]: raise Refused(409, "sidecar.id-mismatch")
    with closing(_open(path(db), "rw")) as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            meta = _meta(c)
            if value["expectedRevision"] != meta["revision"]: raise Refused(409, "sidecar.stale")
            name = _copy(path(db), backups(db), _name("", meta["revision"]))
        finally:
            c.execute("ROLLBACK")
    return {"backup": name, "revision": meta["revision"]}


def _verified(db, candidate, sidecar_id):
    state, meta = _inspect(candidate, binding(db))
    if state != "ready" or meta["sidecarId"] != sidecar_id: return False
    with closing(_open(candidate, "ro")) as c:
        return all(s["integrity"] == "ok" and s["review"] == "ok" for s in _sets(c)) \
            and all(_transfer_view(c, row)["integrity"] == "ok" for row in c.execute(f"SELECT {TRANSFER_COLUMNS} FROM transfers ORDER BY seq").fetchall()) \
            and all(x["integrity"] == "ok" for x in _editor_views(c, checked=False) + _wire_views(c))


def restore(store, value):
    db = store.path; meta = _ready(db)
    _shape(value, ("sidecarId", "expectedRevision", "backup"), keyed=False)
    if not isinstance(value["backup"], str) or not BACKUP.fullmatch(value["backup"]): raise Refused(422, "sidecar.request", "backup")
    if value["sidecarId"] != meta["sidecarId"]: raise Refused(409, "sidecar.id-mismatch")
    if value["expectedRevision"] != meta["revision"]: raise Refused(409, "sidecar.stale")
    source = backups(db)/value["backup"]
    if not source.is_file(): raise Refused(422, "sidecar.backup-unknown")
    fd, tmp = tempfile.mkstemp(prefix=".restore.", suffix=".tmp", dir=path(db).parent); os.close(fd)
    try:
        shutil.copyfile(source, tmp)
        try: ok = _verified(db, tmp, meta["sidecarId"])
        except sqlite3.Error: ok = False
        if not ok: raise Refused(422, "sidecar.backup-invalid")
        with closing(_open(path(db), "rw")) as c:
            c.execute("ATTACH DATABASE ? AS b", (f"{Path(tmp).resolve().as_uri()}?mode=ro",))
            try:
                c.execute("BEGIN IMMEDIATE")
                meta = _meta(c)
                if value["expectedRevision"] != meta["revision"]: raise Refused(409, "sidecar.stale")
                saved = _copy(path(db), backups(db), _name("", meta["revision"])); new = meta["revision"] + 1
                c.execute("INSERT INTO restore_guard VALUES (1)")
                for t in reversed(CONTENT): c.execute(f"DELETE FROM main.{t}")
                for t in CONTENT: c.execute(f"INSERT INTO main.{t} SELECT * FROM b.{t}")
                c.execute("UPDATE meta SET revision=? WHERE id=1", (new,))
                c.execute("INSERT INTO restores (sidecar_revision, backup, saved, restored_at) VALUES (?,?,?,?)", (new, value["backup"], saved, _now()))
                c.execute("DELETE FROM restore_guard")
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction: c.execute("ROLLBACK")
                raise
            finally:
                c.execute("DETACH DATABASE b")
    finally:
        os.unlink(tmp)
    return {"revision": new, "backup": value["backup"], "saved": saved}


def migrate(store, value):
    if value != {}: raise Refused(422, "sidecar.request", "migrate takes {}")
    db = store.path; state, _ = _state(db)
    if state == "ready": return status(db)
    if state != "older": raise Refused(409, "sidecar." + state)
    with closing(_open(path(db), "rw")) as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            meta = _meta(c)
            old = meta["schemaVersion"]
            if old not in ADDED: raise Refused(409, "sidecar.older", "no migration from " + str(old))
            _copy(path(db), backups(db), _name(f"v{old}-", meta["revision"]))
            for t in TRIGGERS[old]:
                for op in ("update", "delete"): c.execute(f"DROP TRIGGER {t}_immutable_{op}")
            for statement in ADDED[old] + _triggers(IMMUTABLE, True): c.execute(statement)
            c.execute("UPDATE meta SET schema_version=?, revision=revision+1 WHERE id=1", (SCHEMA_VERSION,))
            c.execute("COMMIT")
        except BaseException:
            if c.in_transaction: c.execute("ROLLBACK")
            raise
    return status(db)
