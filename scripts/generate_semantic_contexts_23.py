"""Synthetic fixtures for editor 2.3.0 semantic contexts: wire semantic definitions, contexts and refused variants.

Written by Tyr, not taken from any product or interpreter. `--check` fails when a generated file is out of date.
The expected results live in oracle.json, written separately from the rules and these files.
"""
import copy, hashlib, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R/"backend"))
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/semantic-context-2.3.0"
AT = "2026-12-18T09:00:00Z"
URN = "urn:tyr:concept:syn."


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"


def leaf(mid, vt, unit, role, sem, rng=None, desc=None):
    return {"memberId": mid, "name": mid, "semanticId": URN + sem, "description": desc or f"Synthetic member {mid}.",
            "valueType": vt, "unit": unit, "role": role, "range": rng}


KNOWN = lambda c: {"status": "known", "code": c}
NA = {"status": "not-applicable"}


def model(version, good_sem="good-count-work-order", schema="2.12.0", drop_role=False):
    good = leaf("good-count", "Int32", KNOWN("1"), "measurement", good_sem)
    if drop_role: del good["role"]
    return {"kind": "semantic-definition", "schemaVersion": schema, "id": "syn-line-model", "version": version, "members": [
        leaf("temp", "Double", KNOWN("Cel"), "measurement", "line-temperature", {"low": "-50", "high": "250"}),
        good,
        leaf("state", "Int32", KNOWN("1"), "status", "operation-state", {"low": "0", "high": "2"}),
        {"memberId": "order", "name": "order", "semanticId": URN + "work-order", "description": "Synthetic work-order structure.", "valueType": "Structure",
         "members": [leaf("product-code", "String", NA, "measurement", "product-code")]},
        {"memberId": "zones", "name": "zones", "semanticId": URN + "zones", "description": "Synthetic zone array.", "valueType": "StructureArray",
         "shape": [3], "lowerBounds": [1], "members": [leaf("temp", "Double", KNOWN("Cel"), "measurement", "zone-temperature")]}]}


WIRE = {"line-1.0.0.json": model("1.0.0"), "line-1.1.0.json": model("1.1.0"),
        "line-2.0.0.json": model("2.0.0", good_sem="good-count-lifetime"),
        "line-3.0.0-unsupported-version.json": model("3.0.0", schema="2.13.0"),
        "line-4.0.0-no-role.json": model("4.0.0", drop_role=True)}


def raw(name): return dump(WIRE[name]).encode("utf-8")


def pin(name, version=None, sha=None):
    return {"kind": "semantic-definition", "id": "syn-line-model", "version": version or WIRE[name]["version"],
            "sha256": sha or hashlib.sha256(raw(name)).hexdigest()}


def yes(reason, ref="synthetic review note"):
    return {"status": "confirmed", "evidenceBasis": "declared-by-reviewer", "reviewer": "synthetic-reviewer-a", "reason": reason, "decidedAt": AT, "evidenceRefs": [ref]}


def no(reason="not reviewed"): return {"status": "unknown", "reason": reason}


def disputed(reason):
    c = yes(reason); c["status"] = "disputed"; c["reviewer"] = "synthetic-reviewer-b"; return c


def text(t, conf): return {"text": t, "confirmation": conf} if t is not None else {"confirmation": conf}
def val(v, conf): return {"value": v, "confirmation": conf}


def path(*steps):
    out = []
    for s in steps: out.append({"kind": "index", "indices": list(s)} if isinstance(s, tuple) else {"kind": "member", "memberId": s})
    return out


def stamp(doc):
    doc["digest"] = ii.digest(doc); return doc


def ref(doc): return {"kind": "semantic-context", "contractVersion": "2.3.0", "id": doc["id"], "version": doc["version"], "digest": doc["digest"]}


def context(cid, version, wire, member_path, body, previous=None):
    b = {"semanticDefinition": wire, "memberPath": member_path, "previousContextRef": ref(previous) if previous else None}
    b.update({k: v for k, v in body.items() if k not in b})
    return stamp({"kind": "semantic-context", "contractVersion": "2.3.0", "id": "synthetic/context/" + cid, "version": version, "body": b})


def body(definition, identity, scope, observation, period, quantity, absent, undefined, entries, dict_conf):
    return {"businessDefinition": definition, "identityBasis": identity, "workScope": scope, "observation": observation, "period": period,
            "quantityCategory": quantity, "validity": {"absent": absent, "undefinedCode": undefined},
            "codeDictionary": {"entries": entries, "confirmation": dict_conf}}


def valid():
    w1 = pin("line-1.0.0.json")
    temp = context("temp", "1.0.0", w1, path("temp"), body(
        text("Temperature of the line's main zone at the moment of reading.", yes("stated in the synthetic line description")),
        text("One production line.", yes("one model per line")),
        val("unscoped", yes("a reading is not tied to work")), val("instantaneous", yes("a reading")), text(None, no("not needed for an instantaneous value")),
        val("not-a-quantity", yes("a temperature is not a count")), val("error", yes("a missing reading is an error, never zero")),
        val("not-applicable", yes("no codes")), [], yes("the member has no codes")))
    good1 = context("good-count", "1.0.0", w1, path("good-count"), body(
        text("Completed count of the selected work order minus the rejected count of the same order.", yes("synthetic production rules")),
        text(None, no("which machine unit counts is not stated yet")),
        val("work-order", yes("count restarts per work order")), val("interval", yes("counts over the work order")),
        text("From the start of the work order to the moment of reading.", yes("synthetic production rules")),
        val("good", yes("rejects excluded")), val("error", yes("missing count is an error")),
        val("not-applicable", yes("no codes")), [], no()))
    good2 = context("good-count", "2.0.0", w1, path("good-count"), dict(good1["body"], identityBasis=text("One production line.", yes("one model per line")),
                    businessDefinition=text(good1["body"]["businessDefinition"]["text"], yes("checked again against synthetic rules", "synthetic review note 2"))), previous=good1)
    w2 = pin("line-2.0.0.json")
    good3 = context("good-count", "3.0.0", w2, path("good-count"), dict(good2["body"],
                    workScope=val("lifetime", yes("now counts over the machine's life")), quantityCategory=val("total", yes("rejects included")),
                    businessDefinition=text("All parts the line completed since it was installed.", yes("new definition with a new URI")),
                    observation=val("cumulative", yes("never restarts")), period=text("Since installation.", yes("synthetic production rules"))), previous=good2)
    state = context("state", "1.0.0", w1, path("state"), body(
        text("Operating state of the line; an active alarm wins over the running bit.", yes("synthetic state rules")),
        text("One production line.", yes("one model per line")),
        val("unscoped", yes("state is not tied to work")), val("not-applicable", yes("a state code is not a measured amount")), text(None, no()),
        val("not-a-quantity", yes("a state code is not a count")), val("error", yes("a missing state is an error, never STOP")),
        val("unknown-state", yes("an undefined code is an unknown state, never STOP")),
        [{"code": 0, "meaning": "STOP", "priority": 2}, {"code": 1, "meaning": "RUN", "priority": 1}, {"code": 2, "meaning": "FAULT", "priority": 0}],
        yes("synthetic state table")))
    zone = context("zone-2-temp", "1.0.0", w1, path("zones", (2,), "temp"), dict(temp["body"], businessDefinition=text("Temperature of zone 2 at the moment of reading.", yes("synthetic line description"))))
    product = context("product-code", "1.0.0", w1, path("order", "product-code"), body(
        text("Product code of the selected work order.", yes("synthetic production rules")), text("One production line.", yes("one model per line")),
        val("work-order", yes("belongs to the selected order")), val("not-applicable", yes("a code, not an amount")), text(None, no()),
        val("not-a-quantity", yes("not a count")), val("error", yes("missing code is an error")), val("not-applicable", yes("no codes")), [], yes("no codes")))
    blank = context("good-count-blank", "1.0.0", w1, path("good-count"), body(
        text(None, no()), text(None, no()), val("unknown", no()), val("unknown", no()), text(None, no()), val("unknown", no()),
        val("unknown", no()), val("unknown", no()), [], no()))
    argued = context("state-disputed", "1.0.0", w1, path("state"), dict(state["body"], workScope=val("unscoped", disputed("state may belong to a shift"))))
    return {"temp": temp, "good-count-1": good1, "good-count-2": good2, "good-count-3": good3, "state": state, "zone-2-temp": zone,
            "product-code": product, "good-count-blank": blank, "state-disputed": argued}


def variants(v):
    """Refused variants: (name, document, previous chain). Each changes one thing and is restamped unless the digest is the point."""
    out = []

    def var(name, base, change, previous=(), restamp=True):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d)
        out.append((name, stamp(d) if restamp else dict(d, digest=v[base]["digest"]), list(previous)))

    def setp(*keys_value):
        *keys, value = keys_value
        def f(d):
            t = d["body"]
            for k in keys[:-1]: t = t[k]
            t[keys[-1]] = value
        return f

    var("digest-not-restamped", "temp", setp("businessDefinition", text("Changed after stamping.", yes("x"))), restamp=False)
    var("version-2-2-0", "temp", lambda d: d.update(contractVersion="2.2.0"))
    var("extra-field", "temp", setp("note", "not in the contract"))
    var("confirmed-without-reviewer", "temp", lambda d: d["body"]["observation"]["confirmation"].pop("reviewer"))
    var("evidence-basis-from-interpreter", "temp", lambda d: d["body"]["observation"]["confirmation"].update(evidenceBasis="observed-in-artifact"))
    var("wire-bytes-changed", "temp", setp("semanticDefinition", pin("line-1.0.0.json", sha="0" * 64)))
    var("wire-missing", "temp", setp("semanticDefinition", pin("line-1.0.0.json", version="9.0.0")))
    var("wire-mislabelled", "temp", setp("semanticDefinition", pin("line-1.0.0.json", version="1.1.0")))
    var("wire-schema-version-unsupported", "temp", setp("semanticDefinition", pin("line-3.0.0-unsupported-version.json")))
    var("wire-schema-invalid", "temp", setp("semanticDefinition", pin("line-4.0.0-no-role.json")))
    var("path-to-structure", "product-code", setp("memberPath", path("order")))
    var("path-array-without-index", "zone-2-temp", setp("memberPath", path("zones", "temp")))
    var("path-index-out-of-range", "zone-2-temp", setp("memberPath", path("zones", (4,), "temp")))
    var("path-member-missing", "temp", setp("memberPath", path("humidity")))
    var("unknown-but-confirmed", "temp", setp("observation", val("unknown", yes("guessed"))))
    var("text-missing-but-confirmed", "temp", setp("identityBasis", text(None, yes("guessed"))))
    var("value-but-unconfirmed", "temp", setp("quantityCategory", val("not-a-quantity", no())))
    var("other-scope-without-text", "temp", setp("workScope", val("other", yes("some scope"))))
    var("quantity-on-status-code", "state", setp("quantityCategory", val("good", yes("x"))))
    var("quantity-on-string", "product-code", setp("quantityCategory", val("total", yes("x"))))
    var("not-applicable-observation-on-measurement", "temp", setp("observation", val("not-applicable", yes("x"))))
    var("not-applicable-undefined-code-on-status", "state", setp("validity", "undefinedCode", val("not-applicable", yes("x"))))
    var("status-without-codes", "state", setp("codeDictionary", {"entries": [], "confirmation": yes("no codes")}))
    var("codes-unconfirmed", "state", setp("codeDictionary", "confirmation", no()))
    var("code-duplicate", "state", setp("codeDictionary", "entries", [{"code": 0, "meaning": "STOP", "priority": 1}, {"code": 0, "meaning": "IDLE", "priority": 0}]))
    var("code-type-string-for-int", "state", setp("codeDictionary", "entries", [{"code": "0", "meaning": "STOP", "priority": 1}, {"code": 1, "meaning": "RUN", "priority": 0}]))
    var("code-null", "state", setp("codeDictionary", "entries", [{"code": None, "meaning": "STOP", "priority": 1}, {"code": 1, "meaning": "RUN", "priority": 0}]))
    var("code-out-of-range", "state", setp("codeDictionary", "entries", [{"code": 0, "meaning": "STOP", "priority": 1}, {"code": 7, "meaning": "SERVICE", "priority": 0}]))
    var("code-priority-partial", "state", setp("codeDictionary", "entries", [{"code": 0, "meaning": "STOP", "priority": 1}, {"code": 1, "meaning": "RUN"}]))
    var("code-priority-tie", "state", setp("codeDictionary", "entries", [{"code": 0, "meaning": "STOP", "priority": 1}, {"code": 1, "meaning": "RUN", "priority": 1}]))
    g1, g2 = v["good-count-1"], v["good-count-2"]
    var("meaning-changed-same-uri", "good-count-2", setp("workScope", val("lifetime", yes("now lifetime"))), previous=[g1])
    var("meaning-changed-same-uri-new-definition-version", "good-count-2", lambda d: (setp("semanticDefinition", pin("line-1.1.0.json"))(d), setp("quantityCategory", val("total", yes("rejects included")))(d)), previous=[g1])
    var("previous-digest-wrong", "good-count-2", setp("previousContextRef", dict(ref(g1), digest="1" * 64)), previous=[g1])
    var("previous-version-not-lower", "good-count-2", lambda d: d.update(version="1.0.0"), previous=[g1])
    var("previous-other-member", "good-count-2", setp("previousContextRef", ref(v["temp"])), previous=[v["temp"]])
    var("previous-not-supplied", "good-count-2", lambda d: None, previous=[])
    var("previous-supplied-but-not-named", "temp", lambda d: None, previous=[g1])
    var("chain-break-deeper", "good-count-3", lambda d: None, previous=[g2])
    return out


def files():
    v = valid(); out = {}
    for name in WIRE: out[f"wire/{name}"] = raw(name)
    out["wire/manifest.json"] = dump([{"file": n, "kind": "semantic-definition", "id": "syn-line-model", "version": WIRE[n]["version"]} for n in WIRE]).encode("utf-8")
    m = json.loads(out["wire/manifest.json"]); m.append({"file": "line-1.0.0.json", "kind": "semantic-definition", "id": "syn-line-model", "version": "1.1.0"})
    m = [e for e in m if not (e["file"] == "line-1.1.0.json")]
    out["wire/manifest-mislabelled.json"] = dump(m).encode("utf-8")
    cases = []
    chains = {"good-count-2": ["good-count-1"], "good-count-3": ["good-count-2", "good-count-1"]}
    for name, doc in v.items():
        out[f"valid/{name}.json"] = dump(doc).encode("utf-8")
        cases.append({"case": name, "context": f"valid/{name}.json", "previous": [f"valid/{p}.json" for p in chains.get(name, [])], "wire": "wire/manifest.json"})
    names = {d["digest"]: n for n, d in v.items()}
    for name, doc, previous in variants(v):
        out[f"refused/{name}.json"] = dump(doc).encode("utf-8")
        cases.append({"case": name, "context": f"refused/{name}.json", "previous": [f"valid/{names[p['digest']]}.json" for p in previous],
                      "wire": "wire/manifest-mislabelled.json" if name == "wire-mislabelled" else "wire/manifest.json"})
    out["cases.json"] = dump({"note": "Synthetic editor 2.3.0 semantic-context cases. Expected results are in oracle.json.", "cases": cases}).encode("utf-8")
    return out


def main():
    check = "--check" in sys.argv; stale = []
    for rel, data in files().items():
        p = OUT/rel
        if check:
            if not p.is_file() or p.read_bytes() != data: stale.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    if stale: print("stale: " + ", ".join(stale)); sys.exit(1)
    print("ok")


if __name__ == "__main__":
    main()
