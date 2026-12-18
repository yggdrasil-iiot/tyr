"""Editor 2.11.0: a generation contract that may read PLC registers directly, join two words, pick an array element and
checks the value flow of its graph by the preview engine's rules (P4-F C2b-1).

Built on 2.7.0 (claim accounts, representation, unit relation). A PLC source names no snapshot node, so the contract names
it and a reviewer decision about that node carries the address match; address texts are never compared. Word roles and
element indices are declared with a decision each and compared with the graph; the free-text claims that state them are
accounted but never read. value_flow() mirrors the type, unit and stage rules of backend/preview.py for the graph nodes
the value depends on and refuses where the engine would refuse whatever the value. Nothing is run.
"""
from decimal import Decimal
import fixed_arrays
import bounded_arithmetic as arithmetic
import validate_contracts as vc
import interpretation_contracts_23 as c23
import interpretation_contracts_24 as c24
import interpretation_contracts_27 as c27
import interpretation_intake as ii
from interpretation_intake import Violation

VERSION = "2.11.0"
KINDS = {"generation-contract"}
OPS = c24.OPS | {"decode-u32-words", "array-element"}
STRUCTURE_OPS = {"decode-u32-words", "array-element"}
INTEGER = {"Int16", "UInt16", "Int32", "UInt32", "Int64"}
NUMERIC = {"Int16", "UInt16", "Int32", "UInt32", "Int64", "Float32", "Float64", "Double", "Decimal"}
KNOWN = lambda code: {"status": "known", "code": code}


class Flow(Exception):
    def __init__(self, code): self.code = code


def _own(doc, version=VERSION):
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") not in KINDS: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != version: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, doc["kind"])
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{doc['kind']}:{doc['id']}")


def is_plc(src): return (src.get("sourceKind"), src.get("accessMode"), (src.get("access") or {}).get("kind")) == ("plc", "read", "device-register")


def _source_sig(src):
    return {"type": "FixedArray" if "fixedArray" in src else src["rawRepresentation"]["valueType"], "unit": src["unit"], "stage": src.get("inputStage"), "source": src}


def value_flow(graphs, sources, result, node_id):
    """The signature the engine gives the result node, by its rules for type, unit and stage. Raises Violation
    editor.graph-flow-invalid at the first node the engine would refuse whatever the value."""
    by_key = {c24._key(s): s for s in sources.values()}
    memo = {}

    def sig(endpoint, g):
        if endpoint["kind"] == "source": return _source_sig(by_key[c24._key(endpoint["sourceRef"])])
        return node(c24._key(endpoint["graphRef"]) if endpoint["kind"] == "graph" else g, endpoint["nodeId"])

    def node(g, nid):
        if (g, nid) in memo: return memo[(g, nid)]
        doc = graphs[g]; n = next(x for x in doc["nodes"] if x["nodeId"] == nid)
        if n["op"] == "bounded-selector" and "previousIndex" in n["inputs"]: raise Violation("editor.selector-previous-index", f"{g[0]}:{nid}")
        values = {name: sig(ep, g) for name, ep in n["inputs"].items()}
        try: out = _rule(doc, n, values)
        except Flow as f: raise Violation("editor.graph-flow-invalid", f"{g[0]}:{nid}:{f.code}")
        memo[(g, nid)] = out
        return out

    return node(result, node_id)


def _rule(doc, n, values):
    op = n["op"]
    if op == "decode-u32-words":
        if set(values) != {"low", "high"} or any(v["type"] != "UInt16" or v["stage"] != "raw" or v["unit"] != {"status": "not-applicable"} for v in values.values()):
            raise Flow("graph.input-type")
        return {"type": "UInt32", "unit": n["unit"], "stage": None}
    if op == "array-element":
        v = values.get("value")
        if v is None or v["type"] != "FixedArray": raise Flow("array.input-type")
        try: g = fixed_arrays.geometry(v["source"])
        except fixed_arrays.ArrayError as e: raise Flow(e.code)
        if len(n["indices"]) != len(g["shape"]) or any(not lo <= i <= hi for i, lo, hi in zip(n["indices"], g["lowerBounds"], g["upperBounds"])): raise Flow("array.index")
        element = v["source"]["rawRepresentation"]["valueType"]
        if element != n["valueType"] or v["unit"] != n["unit"]: raise Flow("graph.output-type")
        return {"type": element, "unit": v["unit"], "stage": v["stage"]}
    if op == "bounded-selector":
        ix = values["index"]
        if ix["type"] not in INTEGER or ix["unit"] != KNOWN("1"): raise Flow("selector.index-type")
        cands = [values[f"candidate{i}"] for i in range(sum(k.startswith("candidate") for k in values))]
        if any(v["type"] != n["valueType"] or v["type"] == "FixedArray" for v in cands): raise Flow("selector.candidate-type")
        if any(v["unit"] != n["unit"] or v["unit"]["status"] == "unknown" for v in cands): raise Flow("selector.candidate-unit")
        if n.get("defaultCandidate", 0) >= len(cands): raise Flow("selector.default-range")
        # As the workspace check (scripts/p3a_contracts.py): any engineered candidate makes the selection engineered.
        return {"type": n["valueType"], "unit": n["unit"], "stage": "already-engineered" if any(v["stage"] == "already-engineered" for v in cands) else "derived"}
    if op == "identity":
        v = values["value"]
        if v["type"] != n["valueType"] or v["unit"] != n["unit"]: raise Flow("graph.output-type")
        return v
    if op in arithmetic.OPS:
        if doc["schemaVersion"] not in ("2.15.0", "2.17.0"): raise Flow("arithmetic.schema-version")
        if set(values) != {"left", "right"} or any(v["type"] not in NUMERIC for v in values.values()): raise Flow("graph.input-type")
        if n["valueType"] != "Decimal": raise Flow("graph.output-type")
        try: unit = arithmetic.unit_for(op, values["left"]["unit"], values["right"]["unit"])
        except ValueError as e: raise Flow(str(e))
        if unit != n["unit"]: raise Flow("graph.output-unit")
        return {"type": "Decimal", "unit": unit, "stage": "derived"}
    if op in ("sqrt", "clamp"):
        v = values["value"]; unit = v["unit"]
        if v["type"] not in NUMERIC: raise Flow("graph.input-type")
        if n["valueType"] != "Decimal": raise Flow("graph.output-type")
        if unit.get("status") != "known" or (op == "sqrt" and unit != KNOWN("1")): raise Flow("graph.input-unit")
        if unit != n["unit"]: raise Flow("graph.output-unit")
        if op == "sqrt" and (n.get("precision") != 34 or n.get("rounding") != "half-even"): raise Flow("value.sqrt-policy")
        if op == "clamp" and _dec(n["low"]) > _dec(n["high"]): raise Flow("graph.clamp-range")
        return {"type": "Decimal", "unit": unit, "stage": "derived"}
    # subtract, linear, unit-convert
    if any(v["type"] not in NUMERIC for v in values.values()): raise Flow("graph.input-type")
    if n["valueType"] != "Decimal": raise Flow("graph.output-type")
    first = next(iter(values.values())); unit = first["unit"]
    if op == "subtract":
        if set(values) != {"left", "right"}: raise Flow("graph.input-type")
        if any(v["unit"] != unit for v in values.values()) or unit.get("code") not in ("Pa", "kPa", "bar", "1"): raise Flow("graph.input-unit")
    elif op == "linear":
        if first["stage"] == "already-engineered" and (_dec(n["factor"]) != 1 or _dec(n["offset"]) != 0): raise Flow("mapping.double-transform")
    else:
        if unit != KNOWN(n["from"]) or (n["from"], n["to"]) not in vc.UNIT_CONVERSIONS: raise Flow("graph.input-unit")
        unit = KNOWN(n["to"])
    if unit != n["unit"] or unit["status"] != "known": raise Flow("graph.output-unit")
    return {"type": "Decimal", "unit": unit, "stage": "derived"}


def _dec(text): return Decimal(text)


def check_generation_contract_211(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts=()):
    """One 2.11.0 generation contract. Refuses with one code; otherwise returns verdicts and blockers."""
    return check(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts, VERSION, OPS)


def check(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts, version, ops):
    """The 2.11.0 rules, and the 2.12.0 rules when ops allow bounded-selector (interpretation_contracts_212)."""
    selectors_allowed = "bounded-selector" in ops
    _own(contract, version); b = contract["body"]
    side = c24.snapshot_side(b, snapshot, bundle, profile, decisions)
    r = b["semanticContextRef"]
    if not isinstance(context, dict) or [r[k] for k in ("kind", "contractVersion", "id", "version", "digest")] != [context.get(k) for k in ("kind", "contractVersion", "id", "version", "digest")]:
        raise Violation("pin.semantic-context-mismatch", r["id"])
    meaning = c23.check_semantic_context_23(context, wire, previous_contexts)
    side = side()

    a = b["assembly"]; cb = context["body"]
    if (a["semanticDefinition"], a["memberPath"]) != (cb["semanticDefinition"], cb["memberPath"]): raise Violation("pin.semantic-context-mismatch", "semanticDefinition/memberPath")
    semantic, target, mapping_set = (c23.wire_document(a[k], wire) for k in ("semanticDefinition", "targetInstance", "mappingSet"))
    graphs, sources = {}, {}
    for p in a["graphs"]:
        if c24._key(p) in graphs: raise Violation("editor.graph-pins-mismatch", f"{p['id']}:{p['version']}")
        graphs[c24._key(p)] = c23.wire_document(p, wire)
    for p in a["sources"]:
        if c24._key(p) in sources: raise Violation("editor.input-pins-mismatch", f"{p['id']}:{p['version']}")
        sources[c24._key(p)] = c23.wire_document(p, wire)
    m = next((x for x in mapping_set["mappings"] if x["mappingId"] == a["mappingId"]), None)
    if m is not None and m["valueRef"]["kind"] != a["shape"]: raise Violation("editor.assembly-shape-unsupported", a["shape"])
    if a["shape"] == "source" and graphs: raise Violation("editor.graph-pins-mismatch", "source")
    # The selection policy: referenced to a selector's out-of-range policy when the pinned graphs select (2.12.0).
    chosen = [n for k in sorted(graphs) for n in graphs[k]["nodes"] if n["op"] == "bounded-selector"] if selectors_allowed else []
    holders = {name: {f: m for f in fs} for name, fs in c23.POLICY_FIELDS.items()} if m is not None else None
    if holders is not None and chosen: holders["selection"] = {"outOfRange": chosen[0]}

    known = {d["digest"]: d for d in decisions}
    roles, reasons = c27.claim_roles(b, snapshot, side, known)
    claims = side["claims"]
    scale_claims = {i for i, role in roles.items() if role == "scale"}
    structure_nodes = {claims[i]["subject"]["nodeId"] for i, role in roles.items() if role == "structure"}
    edges = {e["edgeId"]: e for e in side["sb"]["referenceEdges"]}
    entries = b["inputBindings"]

    def source_rule(src, profile_):
        if is_plc(src): pass
        elif (src.get("sourceKind"), (src.get("access") or {}).get("kind"), (src.get("rawRepresentation") or {}).get("mode")) == ("solution-tag", "solution-tag", "typed"):
            if not any(s["product"] == src["access"]["solutionName"] and src["access"]["solutionVersion"] in s["versions"] for s in profile_["body"]["supports"]):
                raise Violation("wire.solution-unsupported", src["access"]["solutionName"])
        else: raise Violation("editor.assembly-shape-unsupported", src["id"])
        if src["status"] != "ready": raise Violation("wire.source-not-ready", src["id"])

    def bind_rule(src, nodes, key, inside):
        mine = [x for x in entries if x["sourceId"] == src["id"]]
        if not is_plc(src):
            if any("addressDecisionRef" in x for x in mine): raise Violation("editor.input-bindings-mismatch", src["id"])
            hits = [n for n in nodes.values() if (n["namespace"], n["nativeId"]) == (key[0], src["access"]["tagPath"])]
            if not hits: raise Violation("wire.tag-path-mismatch", src["access"]["tagPath"])
            if len(hits) > 1: raise Violation("editor.native-key-ambiguous", src["access"]["tagPath"])
            nid = hits[0]["nodeId"]
        else:
            if not mine: raise Violation("editor.input-bindings-mismatch", src["id"])
            x = mine[0]; nid = x["nativeNodeId"]
            if nid not in nodes: raise Violation("editor.input-bindings-mismatch", nid)
        if nodes[nid]["kind"] in c24.NOT_READABLE: raise Violation("editor.input-node-kind-unsupported", nid)
        if nid not in inside: raise Violation("editor.input-outside-closure", nid)
        if is_plc(src):
            if not any(c["status"] == "asserted" and c["subject"] == {"nodeId": nid, "field": "address"} for c in claims.values()): raise Violation("editor.address-unclaimed", nid)
            if "addressDecisionRef" not in x: raise Violation("editor.address-undecided", nid)
            c23._decided_about(x["addressDecisionRef"], known, snapshot, nid)
        return nid

    def hook(w):
        accounts, zone, dep_nodes, graphs_, mapping, binding = w["accounts"], w["zone"], w["dep_nodes"], w["graphs"], w["mapping"], w["binding"]
        # Step 8: value flow, by the engine's rules.
        if w["result"] is not None: value_flow(graphs_, w["sources"], w["result"], mapping["valueRef"]["nodeId"])
        named = {nid: {k for g in x.get("graphNodes", []) for k in dep_nodes if (k[0][0], k[1]) == (g["graphId"], g["nodeId"])} for nid, x in accounts.items()}
        node_of = lambda k: next(n for n in graphs_[k[0]]["nodes"] if n["nodeId"] == k[1])
        found = list(reasons)
        # Step 9: structure nodes after the read, then the declared words and elements.
        for nid in sorted(structure_nodes):
            if zone[nid] != "after-read": continue
            if accounts[nid]["account"] == "represented-by-graph":
                if any(node_of(k)["op"] not in STRUCTURE_OPS | ({"bounded-selector"} if selectors_allowed else set()) for k in named[nid]): raise Violation("editor.node-account-invalid", nid)
            elif accounts[nid]["account"] == "not-represented": found.append(("unsupported", f"structure-not-represented:{nid}"))
        st = b["structure"]; inputs = set(binding.values()); by_source = {s["id"]: s for s in w["sources"].values()}
        roles_ = {}
        for x in st["words"]:
            if x["nativeNodeId"] in roles_ or x["nativeNodeId"] not in inputs: raise Violation("editor.word-role-mismatch", x["nativeNodeId"])
            c23._decided_about(x["decisionRef"], known, snapshot, x["nativeNodeId"])
            roles_[x["nativeNodeId"]] = x["role"]
        used, matched, extra_reasons = set(), set(), []
        for k in sorted(k for k in dep_nodes if node_of(k)["op"] == "decode-u32-words"):
            n = node_of(k)
            for port in ("low", "high"):
                ep = n["inputs"].get(port)
                nid = binding.get(ep["sourceRef"]["id"]) if ep and ep["kind"] == "source" else None
                if nid is None or roles_.get(nid) != port: raise Violation("editor.word-role-mismatch", f"{k[0][0]}:{k[1]}")
                used.add(nid)
            extra_reasons.append(("conditional", f"word-signedness-unverified:{k[0][0]}:{k[1]}"))
        for nid in sorted(set(roles_) - used): raise Violation("editor.word-role-mismatch", nid)
        for x in st["arrayElements"]: c23._decided_about(x["decisionRef"], known, snapshot, x["nativeNodeId"])
        for k in sorted(k for k in dep_nodes if node_of(k)["op"] == "array-element"):
            n = node_of(k); ep = n["inputs"].get("value"); label = f"{k[0][0]}:{k[1]}"
            if not ep or ep["kind"] != "source": raise Violation("editor.array-index-mismatch", label)
            hits = [i for i, x in enumerate(st["arrayElements"]) if x["sourceId"] == ep["sourceRef"]["id"] and x["indices"] == n["indices"]]
            if len(hits) != 1: raise Violation("editor.array-index-mismatch", label)
            x = st["arrayElements"][hits[0]]; acc = accounts.get(x["nativeNodeId"], {})
            if acc.get("account") != "represented-by-graph" or k not in named[x["nativeNodeId"]]: raise Violation("editor.array-index-mismatch", label)
            matched.add(hits[0]); extra_reasons.append(("conditional", f"index-range-unverified:{label}"))
        for i, x in enumerate(st["arrayElements"]):
            if i not in matched: raise Violation("editor.array-index-mismatch", x["nativeNodeId"])
        picked = set()
        for x in st.get("selectors", []): c23._decided_about(x["decisionRef"], known, snapshot, x["nativeNodeId"])
        for k in sorted(k for k in dep_nodes if node_of(k)["op"] == "bounded-selector"):
            n = node_of(k); label = f"{k[0][0]}:{k[1]}"
            hits = [i for i, x in enumerate(st.get("selectors", [])) if (x["graphId"], x["nodeId"]) == (k[0][0], k[1])]
            if len(hits) != 1: raise Violation("editor.selector-mismatch", label)
            x = st["selectors"][hits[0]]
            bound = lambda ep: binding.get(ep["sourceRef"]["id"]) if ep["kind"] == "source" else None
            cands = [n["inputs"][f"candidate{i}"] for i in range(sum(name.startswith("candidate") for name in n["inputs"]))]
            if (bound(n["inputs"]["index"]) != x["indexNodeId"] or [bound(ep) for ep in cands] != x["candidateNodeIds"]
                    or (n["outOfRange"], n.get("defaultCandidate")) != (x["outOfRange"], x.get("defaultCandidate"))): raise Violation("editor.selector-mismatch", label)
            acc = accounts.get(x["nativeNodeId"], {})
            if acc.get("account") != "represented-by-graph" or k not in named[x["nativeNodeId"]]: raise Violation("editor.selector-mismatch", label)
            picked.add(hits[0]); extra_reasons += [("conditional", f"selector-out-of-range-unverified:{label}"), ("conditional", f"selector-unselected-not-evaluated:{label}")]
        for i, x in enumerate(st.get("selectors", [])):
            if i not in picked: raise Violation("editor.selector-mismatch", x["nativeNodeId"])
        found += extra_reasons
        # Step 10: transform order (as in 2.7.0).
        up = c27._upstream(graphs_, dep_nodes)
        for i in sorted(side["computed"]["edgeIds"]):
            e = edges[i]
            if e["resolution"] != "resolved" or e["relation"] == "contains": continue
            y, xx = e["owner"]["nodeId"], e["targetNodeId"]
            if zone.get(y) != "after-read" or accounts[y]["account"] != "represented-by-graph" or accounts.get(xx, {}).get("account") != "represented-by-graph": continue
            if any(not any(gx == gy or gx in up[gy] for gx in named[xx]) for gy in named[y]): raise Violation("editor.transform-order-mismatch", y)
        # Representation, unit relation and scale values (as in 2.7.0).
        if w["result"] is None: start = next(iter(w["sources"].values()))["rawRepresentation"]["valueType"]
        else: start = node_of((w["result"], mapping["valueRef"]["nodeId"]))["valueType"]
        found += c27.cast_reasons(start, mapping["transform"])
        status = max((s for s, _ in found), key=c27.ORDER.index, default="representable")
        out_unit = c23._unit_text(mapping["outputUnit"])
        claimed = sorted({claims[i]["value"] for i, role in roles.items() if role == "unit"})
        converts = {(n["from"], n["to"]) for k in dep_nodes for n in [node_of(k)] if n["op"] == "unit-convert"}
        if not claimed: unit = "unclaimed"
        elif claimed == [out_unit]: unit = "same"
        elif all(v == out_unit or (v, out_unit) in converts for v in claimed): unit = "converted"
        else: unit = "declared-synonym"
        compared = sorted(i for i in scale_claims if accounts[claims[i]["subject"]["nodeId"]]["account"] == "represented-by-graph")
        return {"pre": [f"representation:{status}"] if status != "representable" else [],
                "post": [f"scale-value-not-compared:{i}" for i in compared],
                "extra": {"representation": {"status": status, "reasons": [x for _, x in found]}, "unitRelation": unit,
                          "scaleValues": [{"claimId": i, "compared": "not-compared"} for i in compared],
                          "valueFlow": "consistent", "structure": {"words": len(roles_), "arrayElements": len(matched), **({"selectors": len(picked)} if selectors_allowed else {})}}}

    return c24.assess(b, side, snapshot, profile, decisions, meaning, semantic, target, mapping_set, graphs, sources, a["mappingId"], a["memberPath"],
                      exact_pins=True, direct=True, scale_claims=scale_claims, hook=hook, ops=ops, source_rule=source_rule, bind_rule=bind_rule,
                      selection_statuses=("referenced",) if chosen else ("not-applicable",), policy_holders=holders)
