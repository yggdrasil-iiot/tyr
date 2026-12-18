"""P4-F B1a: the opt-in interpretation sidecar, schema version 1 (fixtures/solution-intake/sidecar-1/RULES.md).

The sidecar is a second SQLite file beside the workspace database, `<stem>.interpretations.sqlite3`. It holds the
Mimir snapshot sets taken in for review, as the bytes received. Nothing here touches the workspace database: the
workspace is only read, for the provenance recorded at creation and at each import. The workspace Store never calls
this module, so an editor that never starts the feature never opens, creates or reads the sidecar.

Status opens the file read-only and never creates it. Start creates it all or nothing: a complete file is written
under a temporary name in the same folder and linked to the sidecar path, which fails if a file appeared there.
Every write takes the sidecar's write lock (BEGIN IMMEDIATE) and compares the revision the caller read
(`expectedRevision`); a successful import is recorded under its idempotency key with its reply, so a retry of the
same request returns that reply and a different request under the same key is refused. Stored bytes, sets and
recorded requests are immutable: triggers abort any UPDATE or DELETE.

Integrity is computed again on every read from the stored bytes. A set whose bytes or checks no longer hold is
reported `damaged` and stays listed. The intake checks are interpretation_intake's; this module adds no rule of its
own to a document.
"""
import base64, binascii, hashlib, json, os, re, sqlite3, tempfile, uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import interpretation_intake as ii
import sample_quality

SCHEMA_VERSION = 1
APPLICATION_ID = 0x54595249  # "TYRI": marks the file as a Tyr interpretation sidecar
MAX_FILE = 512 * 1024
KEY = re.compile(r"^[a-z][a-z0-9._-]{0,99}$")
ROLES = (("snapshot", "interpretation-snapshot"), ("bundle", "source-bundle"), ("profile", "interpretation-profile"))
IMMUTABLE = ("blobs", "sets", "requests")
DDL = (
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
) + tuple(f"CREATE TRIGGER {t}_immutable_{op.lower()} BEFORE {op} ON {t} BEGIN SELECT RAISE(ABORT, 'immutable'); END"
          for t in IMMUTABLE for op in ("UPDATE", "DELETE"))


class Refused(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__("Sidecar refused: " + code + (" (" + detail + ")" if detail else "")); self.status = status; self.code = code


def path(db):
    db = Path(db); return db.with_name(db.stem + ".interpretations.sqlite3")


def binding(db): return hashlib.sha256(os.path.normcase(str(Path(db).resolve())).encode("utf-8")).hexdigest()


def sha(raw): return hashlib.sha256(raw).hexdigest()


def _now(): return datetime.now(timezone.utc).isoformat()


def _workspace(store):
    with store.connect() as c: revision, body = c.execute("SELECT revision, body FROM workspace WHERE id=1").fetchone()
    return revision, sample_quality.digest(json.loads(body))


def _open(p, mode):
    c = sqlite3.connect(f"{p.resolve().as_uri()}?mode={mode}", uri=True, timeout=10, isolation_level=None)
    c.execute("PRAGMA foreign_keys=ON"); return c


def _meta(c):
    row = c.execute("SELECT schema_version, sidecar_id, binding, revision FROM meta WHERE id=1").fetchone()
    if row is None or type(row[0]) is not int or type(row[3]) is not int: raise sqlite3.DatabaseError("meta")
    return {"schemaVersion": row[0], "sidecarId": row[1], "binding": row[2], "revision": row[3]}


def _state(db):
    """(state, meta or None). Opens the file read-only; never creates it."""
    p = path(db)
    if not p.exists(): return "absent", None
    try:
        with closing(_open(p, "ro")) as c:
            if c.execute("PRAGMA integrity_check").fetchone() != ("ok",): return "damaged", None
            if c.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID: return "damaged", None
            meta = _meta(c)
    except sqlite3.Error:
        return "damaged", None
    if meta["schemaVersion"] > SCHEMA_VERSION: return "newer", meta
    if meta["schemaVersion"] < SCHEMA_VERSION: return "older", meta
    if meta["binding"] != binding(db): return "foreign", meta
    return "ready", meta


def _documents(raw):
    """role -> parsed document, in role order; the RULES.md section 4 step 6 checks."""
    docs = {}
    for role, kind in ROLES:
        try: doc = ii.parse(raw[role].decode("utf-8"))
        except UnicodeDecodeError: raise ii.Violation("json.invalid", role)
        if not isinstance(doc, dict) or doc.get("kind") != kind: raise Refused(422, "sidecar.role-mismatch", role)
        docs[role] = doc
    ii.check_pinned(docs["snapshot"], docs["bundle"], docs["profile"])
    return docs


def _pins(docs): return {role: ii._pin(docs[role]) for role, _ in ROLES}


def _integrity(c, row):
    snapshot_sha, bundle_sha, profile_sha, pins = row
    try:
        raw = {}
        for role, h in (("snapshot", snapshot_sha), ("bundle", bundle_sha), ("profile", profile_sha)):
            found = c.execute("SELECT body FROM blobs WHERE sha256=?", (h,)).fetchone()
            if found is None or sha(bytes(found[0])) != h: return "damaged"
            raw[role] = bytes(found[0])
        return "ok" if _pins(_documents(raw)) == json.loads(pins) else "damaged"
    except (Refused, ii.Violation, ValueError, KeyError, TypeError, RecursionError):
        return "damaged"


def _sets(c):
    out = []
    for seq, ssha, bsha, psha, pins, srev, wrev, wsha in c.execute(
            "SELECT seq, snapshot_sha256, bundle_sha256, profile_sha256, pins, sidecar_revision, workspace_revision,"
            " workspace_sha256 FROM sets ORDER BY seq").fetchall():
        out.append(dict(json.loads(pins), sidecarRevision=srev, workspaceRevision=wrev, workspaceSha256=wsha,
                        integrity=_integrity(c, (ssha, bsha, psha, pins))))
    return out


def status(db):
    state, meta = _state(db)
    if state == "absent" or state == "damaged": return {"state": state}
    if state != "ready": return {"state": state, "schemaVersion": meta["schemaVersion"]}
    with closing(_open(path(db), "ro")) as c:
        meta = _meta(c)
        return {"state": "ready", "sidecarId": meta["sidecarId"], "schemaVersion": meta["schemaVersion"],
                "revision": meta["revision"], "sets": _sets(c)}


def start(store, value):
    if value != {}: raise Refused(422, "sidecar.request", "start takes {}")
    db = store.path; state, _ = _state(db)
    if state == "ready": return status(db)
    if state != "absent": raise Refused(409, "sidecar." + state)
    target = path(db); revision, digest = _workspace(store)
    fd, tmp = tempfile.mkstemp(prefix="." + target.name + ".", suffix=".tmp", dir=target.parent); os.close(fd)
    try:
        with closing(sqlite3.connect(tmp, isolation_level=None)) as c:
            c.execute(f"PRAGMA application_id={APPLICATION_ID}")
            c.execute("BEGIN")
            for statement in DDL: c.execute(statement)
            c.execute("INSERT INTO meta VALUES (1,?,?,?,0,?,?,?)", (SCHEMA_VERSION, uuid.uuid4().hex, binding(db), _now(), revision, digest))
            c.execute("COMMIT")
        try: os.link(tmp, target)
        except FileExistsError: pass  # another window started it first; report what is there now
    finally:
        os.unlink(tmp)
    state, _ = _state(db)
    if state != "ready": raise Refused(409, "sidecar." + state)
    return status(db)


def _request(value):
    if not isinstance(value, dict) or set(value) != {"sidecarId", "expectedRevision", "idempotencyKey", "files"}:
        raise Refused(422, "sidecar.request", "keys")
    if not isinstance(value["sidecarId"], str): raise Refused(422, "sidecar.request", "sidecarId")
    if type(value["expectedRevision"]) is not int or value["expectedRevision"] < 0: raise Refused(422, "sidecar.request", "expectedRevision")
    if not isinstance(value["idempotencyKey"], str) or not KEY.fullmatch(value["idempotencyKey"]): raise Refused(422, "sidecar.request", "idempotencyKey")
    files = value["files"]
    if not isinstance(files, dict) or set(files) != {r for r, _ in ROLES}: raise Refused(422, "sidecar.request", "files")
    raw = {}
    for role, _ in ROLES:
        if not isinstance(files[role], str): raise Refused(422, "sidecar.request", role)
        try: raw[role] = base64.b64decode(files[role], validate=True)
        except (binascii.Error, ValueError): raise Refused(422, "sidecar.request", role + ": base64")
        if not 0 < len(raw[role]) <= MAX_FILE: raise Refused(422, "sidecar.request", role + ": size")
    return raw


def import_set(store, value):
    db = store.path; state, meta = _state(db)
    if state != "ready": raise Refused(409, "sidecar." + state)
    raw = _request(value)
    if value["sidecarId"] != meta["sidecarId"]: raise Refused(409, "sidecar.id-mismatch")
    request_sha = sample_quality.digest({"sidecarId": value["sidecarId"], "expectedRevision": value["expectedRevision"],
                                         "files": {r: sha(raw[r]) for r, _ in ROLES}})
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
            try: docs = _documents(raw)
            except ii.Violation as e: raise Refused(422, e.code, str(e))
            pins = _pins(docs); s = pins["snapshot"]
            found = c.execute("SELECT seq FROM sets WHERE snapshot_id=? AND snapshot_version=? AND snapshot_digest=?",
                              (s["id"], s["version"], s["digest"])).fetchone()
            if found is not None:
                stored = [x for seq, x in zip([r[0] for r in c.execute("SELECT seq FROM sets ORDER BY seq")], _sets(c)) if seq == found[0]][0]
                reply = {"imported": False, "revision": meta["revision"], "set": stored}
            else:
                revision, digest = _workspace(store); new = meta["revision"] + 1
                for role, _ in ROLES: c.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (sha(raw[role]), raw[role]))
                c.execute("INSERT INTO sets (snapshot_id, snapshot_version, snapshot_digest, snapshot_sha256, bundle_sha256,"
                          " profile_sha256, pins, sidecar_revision, workspace_revision, workspace_sha256, imported_at)"
                          " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (s["id"], s["version"], s["digest"], sha(raw["snapshot"]), sha(raw["bundle"]), sha(raw["profile"]),
                           json.dumps(pins, sort_keys=True), new, revision, digest, _now()))
                c.execute("UPDATE meta SET revision=? WHERE id=1 AND revision=?", (new, meta["revision"]))
                reply = {"imported": True, "revision": new,
                         "set": dict(pins, sidecarRevision=new, workspaceRevision=revision, workspaceSha256=digest, integrity="ok")}
            c.execute("INSERT INTO requests VALUES (?,?,?)", (value["idempotencyKey"], request_sha, json.dumps(reply, sort_keys=True)))
            c.execute("COMMIT")
            return reply
        except BaseException:
            if c.in_transaction: c.execute("ROLLBACK")
            raise
