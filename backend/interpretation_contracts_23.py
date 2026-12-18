"""Editor contract 2.3.0: the semantic context of one wire semantic member, not bound to any snapshot.

The 2.2.0 (P4-F D0) checks in interpretation_intake stay as they are, and check() there takes no 2.3.0
document, so adoption and submission refuse 2.3.0 with contract.version-unsupported. This module has its own
entry points. It reads wire documents as bytes pinned by SHA-256 and validates each against the wire schema
of its own schemaVersion. It never parses a vendor file, runs a preview or decides adoption.

A confirmation is a reviewer's local declaration: evidence, not proof. A field whose value is unknown cannot
be confirmed, and a field nobody confirmed carries no value a consumer could read as confirmed.
"""
import copy, hashlib, json
from functools import lru_cache
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
import interpretation_intake as ii
from interpretation_intake import Violation

R = Path(__file__).resolve().parents[1]
VERSION = "2.3.0"
KINDS = {"semantic-context"}
ENUM_FIELDS = ("workScope", "observation", "quantityCategory")
TEXT_FIELDS = ("businessDefinition", "identityBasis", "period")
VALIDITY_FIELDS = ("absent", "undefinedCode")
NUMERIC = {"Int32", "Double"}
INT32 = (-2**31, 2**31 - 1)
CONTAINERS = {"Structure", "StructureArray"}


def _no_remote(uri): raise ValueError("External schema retrieval prohibited: " + uri)


@lru_cache(maxsize=1)
def _wire_registry():
    reg = Registry(retrieve=_no_remote)
    for p in sorted((R/"contracts").glob("*/*.schema.json")):
        s = json.loads(p.read_text(encoding="utf-8")); res = Resource.from_contents(s)
        reg = reg.with_resource(p.as_uri(), res).with_resource(s["$id"], res)
    return reg


@lru_cache(maxsize=64)
def _wire_validator(kind, version):
    path = R/"contracts"/version/(kind + ".schema.json")
    if not path.is_file(): return None
    s = copy.deepcopy(json.loads(path.read_text(encoding="utf-8"))); s["$id"] = path.as_uri()
    return Draft202012Validator(s, registry=_wire_registry(), format_checker=FormatChecker())


def wire_document(pin, wire):
    """The pinned wire document: raw bytes by SHA-256, its own kind/id/version, and the wire schema of its schemaVersion."""
    key = (pin["kind"], pin["id"], pin["version"]); name = ":".join(key)
    if key not in wire: raise Violation("pin.wire-missing", name)
    if hashlib.sha256(wire[key]).hexdigest() != pin["sha256"]: raise Violation("pin.wire-mismatch", name)
    doc = ii.parse(wire[key].decode("utf-8"))
    if not isinstance(doc, dict) or [doc.get(k) for k in ("kind", "id", "version")] != list(key): raise Violation("pin.wire-identity", name)
    validator = _wire_validator(pin["kind"], str(doc.get("schemaVersion")))
    if validator is None: raise Violation("wire.schema-version-unsupported", f"{name} {doc.get('schemaVersion')}")
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(map(str, e.path)))
    if errors: raise Violation("wire.schema", f"{name}: {errors[0].message}")
    return doc


def resolve_member(semantic, path):
    """The leaf member a 2.3.0 memberPath names, following Structure and StructureArray as the wire logical structures do."""
    nodes, i = semantic["members"], 0
    while i < len(path):
        step = path[i]
        if step["kind"] != "member": raise Violation("context.member-path", f"step {i} is not a member")
        found = [m for m in nodes if m["memberId"] == step["memberId"]]
        if len(found) != 1: raise Violation("context.member-path", f"no member {step['memberId']}")
        n = found[0]; i += 1
        if n["valueType"] == "StructureArray":
            if i >= len(path) or path[i]["kind"] != "index": raise Violation("context.member-path", f"{n['memberId']} needs an index")
            ix = path[i]["indices"]
            if len(ix) != len(n["shape"]): raise Violation("context.member-path", f"{n['memberId']} rank")
            if any(x < b or x >= b + s for x, b, s in zip(ix, n["lowerBounds"], n["shape"])): raise Violation("context.member-path", f"{n['memberId']} index range")
            i += 1
        if n["valueType"] in CONTAINERS:
            if i == len(path): raise Violation("context.member-path", f"{n['memberId']} is not a leaf")
            nodes = n["members"]
        elif i != len(path): raise Violation("context.member-path", f"{n['memberId']} is a leaf")
        else: return n
    raise Violation("context.member-path", "empty")


def _semver(v): return tuple(int(x) for x in v.split("."))


def _own(doc):
    """One 2.3.0 document on its own: kind, version, number rules, schema, digest."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") not in KINDS: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, doc["kind"])
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{doc['kind']}:{doc['id']}")


def _facts(b):
    """(name, value, confirmation) for every field that carries a confirmation; value None means unknown."""
    out = []
    for f in TEXT_FIELDS: out.append((f, b[f].get("text"), b[f]["confirmation"]))
    for f in ENUM_FIELDS:
        v = b[f]["value"]
        if f == "workScope" and v != "unknown": v = (v, b[f].get("text"))
        out.append((f, None if v == "unknown" else v, b[f]["confirmation"]))
    for f in VALIDITY_FIELDS:
        v = b["validity"][f]["value"]; out.append(("validity." + f, None if v == "unknown" else v, b["validity"][f]["confirmation"]))
    entries = b["codeDictionary"]["entries"]
    out.append(("codeDictionary", tuple(sorted((json.dumps(e["code"]), e["meaning"], e.get("priority")) for e in entries)) or None, b["codeDictionary"]["confirmation"]))
    return out


def projection(context):
    """The meaning of a context without who confirmed it or when: two contexts with the same projection say the same thing."""
    return {name: value for name, value, _ in _facts(context["body"])}


def _code_ok(code, member):
    t = member["valueType"]
    if t == "Int32": return type(code) is int and INT32[0] <= code <= INT32[1]
    if t == "Boolean": return type(code) is bool
    if t == "String": return isinstance(code, str) and type(code) is str
    return False


def _in_range(code, rng):
    if rng is None or type(code) is not int: return True
    return float(rng["low"]) <= code <= float(rng["high"])


def _rules(b, member):
    for name, value, conf in _facts(b):
        if name == "codeDictionary": continue  # an empty dictionary can be confirmed for a member that has no codes
        if value is None and conf["status"] != "unknown": raise Violation("context.unknown-confirmed", name)
        if value is not None and conf["status"] == "unknown": raise Violation("context.value-unconfirmed", name)
    if b["workScope"]["value"] == "other" and "text" not in b["workScope"]: raise Violation("context.scope-text-missing", "workScope")
    status = member["role"] == "status"; numeric = member["valueType"] in NUMERIC
    if b["quantityCategory"]["value"] in ("total", "good", "rejected") and (status or not numeric): raise Violation("context.quantity-invalid", member["memberId"])
    if b["observation"]["value"] == "not-applicable" and numeric and not status: raise Violation("context.not-applicable-invalid", "observation")
    entries, dconf = b["codeDictionary"]["entries"], b["codeDictionary"]["confirmation"]["status"]
    if entries and dconf == "unknown": raise Violation("context.value-unconfirmed", "codeDictionary")
    if status and dconf != "unknown" and not entries: raise Violation("context.code-dictionary-missing", member["memberId"])
    if b["validity"]["undefinedCode"]["value"] == "not-applicable" and (status or entries): raise Violation("context.not-applicable-invalid", "validity.undefinedCode")
    seen = set()
    for e in entries:
        if e["code"] is None or not _code_ok(e["code"], member): raise Violation("context.code-type-mismatch", json.dumps(e["code"]))
        key = json.dumps(e["code"])
        if key in seen: raise Violation("context.code-duplicate", key)
        seen.add(key)
        if not _in_range(e["code"], member.get("range")): raise Violation("context.code-out-of-range", key)
    prios = [e.get("priority") for e in entries]
    if entries and (len({p is None for p in prios}) != 1 or (prios[0] is not None and len(set(prios)) != len(prios))): raise Violation("context.code-priority-ambiguous", member["memberId"])


def business_status(context, member):
    """confirmed only when every field the member needs is confirmed; disputed if any is disputed; otherwise unknown.
    A confirmed status records declarations; it proves nothing about the plant."""
    b = context["body"]; need = {"businessDefinition", "identityBasis", "workScope", "observation", "quantityCategory", "validity.absent"}
    if b["observation"]["value"] in ("cumulative", "interval"): need.add("period")
    if b["codeDictionary"]["entries"] or member["role"] == "status": need |= {"codeDictionary", "validity.undefinedCode"}
    states = {name: conf["status"] for name, _, conf in _facts(b) if name in need}
    if "disputed" in states.values(): return "disputed"
    return "confirmed" if set(states.values()) == {"confirmed"} else "unknown"


def unconfirmed(context):
    """The fields this context does not confirm, so a consumer cannot read them as confirmed."""
    return sorted(name for name, _, conf in _facts(context["body"]) if conf["status"] != "confirmed")


def check_semantic_context_23(context, wire, previous=()):
    """One 2.3.0 semantic context, the wire member it is about, and its chain of earlier contexts.

    previous lists the earlier contexts the chain names, newest first. A meaning change (a known value replaced
    by a different known value) is refused while the member keeps its semantic URI: a new meaning needs a new
    URI (MG04). A value becoming known, or a confirmation changing, is not a meaning change.
    """
    _own(context); b = context["body"]
    member = resolve_member(wire_document(b["semanticDefinition"], wire), b["memberPath"])
    _rules(b, member)
    ref, chain, current, changes = b["previousContextRef"], list(previous), context, []
    if ref is None and chain: raise Violation("context.previous-unexpected", context["id"])
    while ref is not None:
        if not chain: raise Violation("context.previous-missing", ref["id"])
        prev = chain.pop(0); _own(prev)
        if [ref[k] for k in ("id", "version", "digest")] != [prev[k] for k in ("id", "version", "digest")]: raise Violation("context.previous-mismatch", ref["id"])
        if _semver(prev["version"]) >= _semver(current["version"]): raise Violation("context.previous-version-order", prev["version"])
        pb = prev["body"]
        if pb["semanticDefinition"]["id"] != current["body"]["semanticDefinition"]["id"] or pb["memberPath"] != current["body"]["memberPath"]:
            raise Violation("context.previous-other-member", prev["id"])
        pmember = resolve_member(wire_document(pb["semanticDefinition"], wire), pb["memberPath"]); _rules(pb, pmember)
        cur_member = resolve_member(wire_document(current["body"]["semanticDefinition"], wire), current["body"]["memberPath"])
        old, new = projection(prev), projection(current)
        changed = sorted(k for k in new if old[k] is not None and new[k] is not None and old[k] != new[k])
        if changed and pmember["semanticId"] == cur_member["semanticId"]: raise Violation("context.meaning-changed-same-uri", ",".join(changed))
        changes.append({"from": prev["version"], "to": current["version"], "changed": changed,
                        "refined": sorted(k for k in new if old[k] is None and new[k] is not None)})
        current, ref = prev, pb["previousContextRef"]
    if chain: raise Violation("context.previous-unexpected", chain[0]["id"])
    return {"memberId": member["memberId"], "semanticId": member["semanticId"], "businessStatus": business_status(context, member),
            "unconfirmed": unconfirmed(context), "changes": changes}
