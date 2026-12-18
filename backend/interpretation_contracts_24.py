"""Editor contract 2.4.0: a generation contract whose value is a node of a value graph.

The single-mapping shape stays on 2.3.0 (interpretation_contracts_23) and the 2.2.0 (P4-F D0) checks stay as they are.
A source of the graph reads a snapshot node, which need not be the endpoint: what the product computes after that read
has to be carried by the graph, and the checker splits the closure into three zones to say which nodes those are.
Nothing here runs the graph, a preview or a virtual case, so virtual equivalence is always not-run.
"""
import interpretation_closure
import interpretation_contracts_23 as c23
import interpretation_intake as ii
from interpretation_intake import Violation

VERSION = "2.4.0"
KINDS = {"generation-contract"}
OPS = {"identity", "linear", "add", "subtract", "multiply", "divide", "unit-convert", "clamp", "sqrt"}  # one value per input, no word decode, no selection
SCALE = "scale"
FACT_CLAIM_FIELD = {"valueType": "dataType", "unit": "unit"}
ZONE_ACCOUNTS = {"input": {"source-input"}, "after-read": {"represented-by-graph", "not-represented"},
                 "before-read": {"claim-considered", "computed-by-product", "not-represented"}}


def _own(doc):
    """One 2.4.0 document on its own: kind, version, number rules, schema, digest."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") not in KINDS: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, doc["kind"])
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{doc['kind']}:{doc['id']}")


def _key(ref): return (ref["id"], ref["version"])


def graph_dependencies(graphs, result):
    """Graphs reachable from the result graph through any graph reference, whole documents included."""
    seen, todo = set(), [result]
    while todo:
        g = todo.pop()
        if g in seen: continue
        if g not in graphs: raise Violation("editor.graph-pins-mismatch", f"{g[0]}:{g[1]}")
        seen.add(g)
        for n in graphs[g]["nodes"]:
            for v in n["inputs"].values():
                if v["kind"] == "graph": todo.append(_key(v["graphRef"]))
    return seen


def output_dependencies(graphs, result_graph, result_node, ops=OPS):
    """Graph nodes the result node depends on, and the sources each of them reads, transitively (ops: the operations allowed)."""
    nodes, sources, memo, active = set(), set(), {}, set()

    def walk(g, nid):
        k = (g, nid)
        if k in memo: return memo[k]
        if k in active: raise Violation("wire.graph-cycle", f"{g[0]}:{nid}")
        found = [n for n in graphs[g]["nodes"] if n["nodeId"] == nid]
        if len(found) != 1: raise Violation("wire.graph-node-missing", f"{g[0]}:{nid}")
        node = found[0]
        if node["op"] not in ops: raise Violation("editor.graph-op-unsupported", f"{g[0]}:{nid}:{node['op']}")
        active.add(k); nodes.add(k); up = set()
        for v in node["inputs"].values():
            if v["kind"] == "source": s = _key(v["sourceRef"]); sources.add(s); up.add(s)
            elif v["kind"] == "node": up |= walk(g, v["nodeId"])
            else:
                ref = _key(v["graphRef"])
                if ref not in graphs: raise Violation("editor.graph-pins-mismatch", f"{ref[0]}:{ref[1]}")
                up |= walk(ref, v["nodeId"])
        active.discard(k); memo[k] = frozenset(up)
        return memo[k]

    walk(result_graph, result_node)
    return nodes, sources, memo


def zones(snapshot, computed, endpoint, inputs):
    """input: nodes a source reads. after-read: nodes reached from the endpoint through closure edges without passing
    an input, the endpoint included unless a source reads it. before-read: the rest of the closure."""
    edges = {e["edgeId"]: e for e in snapshot["body"]["referenceEdges"]}
    out = {}
    for i in computed["edgeIds"]:
        e = edges[i]
        if e["resolution"] == "resolved": out.setdefault(e["owner"]["nodeId"], []).append(e["targetNodeId"])
    after, todo = set(), [] if endpoint in inputs else [endpoint]
    while todo:
        n = todo.pop()
        if n in after or n in inputs: continue
        after.add(n); todo += out.get(n, [])
    reach = {}
    for x in inputs:
        seen, todo = set(), [x]
        while todo:
            n = todo.pop()
            if n in seen: continue
            seen.add(n); todo += out.get(n, [])
        reach[x] = seen
    zone = {n: ("input" if n in inputs else "after-read" if n in after else "before-read") for n in computed["nodeIds"]}
    return zone, reach


# Snapshot node kinds a solution-tag source may not read. Tyr's rule from the fixtures, not a Mimir norm: values are read
# from `tag`, `map-entry` (pio-like) and `operation` (Ignition expression tags, MI-02) nodes.
NOT_READABLE = {"connection", "group", "policy", "opaque"}


def _cast_only(transform): return all(t["op"] == "cast" for t in transform)


def check_generation_contract_24(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts=()):
    """One 2.4.0 generation contract (graph shape). Refuses with one code; otherwise returns verdicts and blockers."""
    _own(contract); b = contract["body"]
    side = snapshot_side(b, snapshot, bundle, profile, decisions)
    r = b["semanticContextRef"]
    if not isinstance(context, dict) or [r[k] for k in ("kind", "contractVersion", "id", "version", "digest")] != [context.get(k) for k in ("kind", "contractVersion", "id", "version", "digest")]:
        raise Violation("pin.semantic-context-mismatch", r["id"])
    meaning = c23.check_semantic_context_23(context, wire, previous_contexts)
    side = side()

    # The assembly: wire documents, then the graph dependencies of the mapping's value.
    a = b["assembly"]; cb = context["body"]
    if (a["semanticDefinition"], a["memberPath"]) != (cb["semanticDefinition"], cb["memberPath"]): raise Violation("pin.semantic-context-mismatch", "semanticDefinition/memberPath")
    semantic, target, mapping_set = (c23.wire_document(a[k], wire) for k in ("semanticDefinition", "targetInstance", "mappingSet"))
    graphs = {}
    for p in a["graphs"]:
        if _key(p) in graphs: raise Violation("editor.graph-pins-mismatch", f"{p['id']}:{p['version']}")
        graphs[_key(p)] = c23.wire_document(p, wire)
    sources = {}
    for p in a["sources"]:
        if _key(p) in sources: raise Violation("editor.input-pins-mismatch", f"{p['id']}:{p['version']}")
        sources[_key(p)] = c23.wire_document(p, wire)
    return assess(b, side, snapshot, profile, decisions, meaning, semantic, target, mapping_set, graphs, sources, a["mappingId"], a["memberPath"], exact_pins=True, direct=False)


def snapshot_side(b, snapshot, bundle, profile, decisions):
    """Steps 2 to 4 that need only the snapshot side. Pins and decisions are checked now; the endpoint and closure
    checks run when the returned function is called, after the semantic context."""
    if not isinstance(snapshot, dict) or snapshot.get("contractVersion") not in c23.SNAPSHOT_VERSIONS:
        raise Violation("editor.snapshot-version-unsupported", str(snapshot.get("contractVersion") if isinstance(snapshot, dict) else None))
    ii.check_pinned(snapshot, bundle, profile); ii.check_decisions(decisions, snapshot)
    ii._ref(b["snapshotRef"], snapshot, "pin.snapshot-mismatch"); ii._ref(b["bundleRef"], bundle, "pin.bundle-mismatch"); ii._ref(b["profileRef"], profile, "pin.profile-mismatch")
    return lambda: _endpoint_side(b, snapshot, profile)


def _endpoint_side(b, snapshot, profile):
    sb = snapshot["body"]; nodes = {n["nodeId"]: n for n in sb["nativeNodes"]}; claims = {c["claimId"]: c for c in sb["claims"]}
    endpoint = b["endpoint"]["nativeNodeId"]
    if endpoint not in nodes: raise Violation("editor.target-missing", endpoint)
    node = nodes[endpoint]; key = (node["namespace"], node["nativeId"])
    if b["endpoint"]["nodeKey"] != {"namespace": key[0], "nativeId": key[1]}: raise Violation("editor.node-key-mismatch", endpoint)
    if sum((n["namespace"], n["nativeId"]) == key for n in nodes.values()) > 1: raise Violation("editor.native-key-ambiguous", endpoint)
    computed = interpretation_closure.closure(snapshot, endpoint, profile["body"]["limits"]["maxReferenceDepth"])
    c = b["closure"]
    if (sorted(c["nodeIds"]), sorted(c["edgeIds"])) != (computed["nodeIds"], computed["edgeIds"]): raise Violation("editor.closure-mismatch", endpoint)
    if c["digest"] != ii.closure_digest(snapshot["digest"], endpoint, c["nodeIds"], c["edgeIds"]): raise Violation("editor.closure-digest-mismatch", endpoint)
    if b["captureScope"] != sb["coverage"]["capture"]: raise Violation("editor.capture-mismatch", b["captureScope"])
    pairs = lambda xs: sorted((x["unresolvedId"], x["relation"]) for x in xs)
    if pairs(b["exclusions"]) != pairs(ii.exclusions(snapshot, computed, endpoint)): raise Violation("editor.exclusions-mismatch", endpoint)
    return {"sb": sb, "nodes": nodes, "claims": claims, "endpoint": endpoint, "key": key, "computed": computed, "inside": set(computed["nodeIds"])}


def assess(b, side, snapshot, profile, decisions, meaning, semantic, target, mapping_set, graphs, sources, mapping_id, member_path, exact_pins, direct,
           selection_statuses=("not-applicable",), policy_holders=None, pre_loss_blockers=(), extra=None, scale_claims=None, hook=None,
           ops=OPS, source_rule=None, bind_rule=None):
    """Step 5 from the mapping on, and steps 6 to 13. exact_pins: the pinned graphs and sources must be exactly the
    ones the value needs (2.4.0); otherwise they are a pool the value draws from (a template application's output).
    direct: a mapping may read one source with no graph (cast steps only). selection_statuses: the statuses the selection
    policy may take. policy_holders: for each policy, the wire fields a `referenced` status may name and the document
    holding each (default: the 2.3.0 fields, all on the mapping). pre_loss_blockers: blockers counted before the
    interpretation-loss check. extra: fields added to the result. scale_claims: the claim ids that state a scale (default:
    the asserted claims whose field is `scale`). hook: called after the scale checks with the working values; it may
    refuse, and returns blockers counted before ("pre") and after ("post") the interpretation-loss check and result fields
    ("extra"). ops: the graph operations allowed. source_rule(src, profile): checks one source in place of the solution-tag
    rule. bind_rule(src, nodes, key, inside): the snapshot node a source reads, in place of the tagPath rule (2.11.0)."""
    sb, nodes, claims, endpoint, key, computed, inside = (side[k] for k in ("sb", "nodes", "claims", "endpoint", "key", "computed", "inside"))
    if scale_claims is None: scale_claims = {i for i, cl in claims.items() if cl["status"] == "asserted" and cl["subject"]["field"] == SCALE}
    scaled = {claims[i]["subject"]["nodeId"] for i in scale_claims}
    found = [m for m in mapping_set["mappings"] if m["mappingId"] == mapping_id]
    if len(found) != 1: raise Violation("wire.mapping-missing", mapping_id)
    m = found[0]
    if m["valueRef"]["kind"] not in (("graph", "source") if direct else ("graph",)): raise Violation("editor.assembly-shape-unsupported", m["valueRef"]["kind"])
    if not _cast_only(m["transform"]): raise Violation("editor.assembly-shape-unsupported", "transform")
    if m["memberPath"] != member_path: raise Violation("wire.member-path-mismatch", mapping_id)
    if mapping_set["targetInstanceRef"] != {"id": target["id"], "version": target["version"]}: raise Violation("wire.target-mismatch", mapping_set["id"])
    if target["semanticDefinitionRef"] != {"id": semantic["id"], "version": semantic["version"]}: raise Violation("wire.target-mismatch", target["id"])
    if m["valueRef"]["kind"] == "graph":
        result = _key(m["valueRef"]["graphRef"])
        reachable = graph_dependencies(graphs, result)
        if exact_pins and reachable != set(graphs): raise Violation("editor.graph-pins-mismatch", f"{result[0]}:{result[1]}")
        dep_nodes, dep_sources, upstream = output_dependencies(graphs, result, m["valueRef"]["nodeId"], ops)
    else:
        result, dep_nodes, dep_sources, upstream = None, set(), {_key(m["valueRef"]["sourceRef"])}, {}
    if exact_pins and dep_sources != set(sources): raise Violation("editor.input-pins-mismatch", ",".join(sorted(i for i, _ in dep_sources ^ set(sources))))
    if not exact_pins:
        if not dep_sources <= set(sources): raise Violation("editor.input-pins-mismatch", ",".join(sorted(i for i, _ in dep_sources - set(sources))))
        sources = {k: v for k, v in sources.items() if k in dep_sources}
    docs = [mapping_set, target, *graphs.values(), *sources.values()]
    if len({d["equipmentInstanceId"] for d in docs}) != 1: raise Violation("wire.equipment-mismatch", mapping_set["id"])
    for k in sorted(sources):
        src = sources[k]
        if source_rule is not None: source_rule(src, profile); continue
        if (src.get("sourceKind"), (src.get("access") or {}).get("kind"), (src.get("rawRepresentation") or {}).get("mode")) != ("solution-tag", "solution-tag", "typed"):  # a PLC source has no sourceKind
            raise Violation("editor.assembly-shape-unsupported", src["id"])
        if not any(s["product"] == src["access"]["solutionName"] and src["access"]["solutionVersion"] in s["versions"] for s in profile["body"]["supports"]):
            raise Violation("wire.solution-unsupported", src["access"]["solutionName"])
        if src["status"] != "ready": raise Violation("wire.source-not-ready", src["id"])
    member = c23.resolve_member(semantic, member_path)

    # Inputs: each source reads exactly one snapshot node of the endpoint's namespace, inside the closure.
    binding = {}
    for k in sorted(sources):
        src = sources[k]
        if bind_rule is not None: binding[src["id"]] = bind_rule(src, nodes, key, inside); continue
        hits = [n for n in nodes.values() if (n["namespace"], n["nativeId"]) == (key[0], src["access"]["tagPath"])]
        if not hits: raise Violation("wire.tag-path-mismatch", src["access"]["tagPath"])
        if len(hits) > 1: raise Violation("editor.native-key-ambiguous", src["access"]["tagPath"])
        if hits[0]["kind"] in NOT_READABLE: raise Violation("editor.input-node-kind-unsupported", src["access"]["tagPath"])
        if hits[0]["nodeId"] not in inside: raise Violation("editor.input-outside-closure", src["access"]["tagPath"])
        binding[src["id"]] = hits[0]["nodeId"]
    declared = [(x["sourceId"], x["nativeNodeId"]) for x in b["inputBindings"]]
    if sorted(declared) != sorted(binding.items()) or len(set(declared)) != len(declared): raise Violation("editor.input-bindings-mismatch", endpoint)
    inputs = set(binding.values())
    zone, reach = zones(snapshot, computed, endpoint, inputs)
    for x in sorted(inputs):
        if any(y != x and y in reach[x] for y in inputs): raise Violation("editor.input-nested", x)

    # Value facts: per input, the source's type and unit against claims about the read node and what it reads;
    # for the output, the final type and the mapping's unit against claims about the nodes after the read.
    known = {d["digest"]: d for d in decisions}
    by_id = {s["id"]: s for s in sources.values()}
    casts = [t for t in m["transform"] if t["op"] == "cast"]
    if result is None: out_type = casts[-1]["to"] if casts else sources[next(iter(dep_sources))]["rawRepresentation"]["valueType"]
    else:
        out_node = next(n for n in graphs[result]["nodes"] if n["nodeId"] == m["valueRef"]["nodeId"])
        out_type = casts[-1]["to"] if casts else out_node["valueType"]
    wanted = {}
    for sid, nid in binding.items():
        src = by_id[sid]
        wanted[("input", sid, "valueType")] = (src["rawRepresentation"]["valueType"], reach[nid], nid)
        wanted[("input", sid, "unit")] = (c23._unit_text(src["unit"]), reach[nid], nid)
    after = {n for n, z in zone.items() if z == "after-read"}
    wanted[("output", None, "valueType")] = (out_type, after, endpoint)
    wanted[("output", None, "unit")] = (c23._unit_text(m["outputUnit"]), after, endpoint)
    facts = {}
    for f in b["valueFacts"]:
        k = (f["target"]["kind"], f["target"].get("sourceId"), f["field"])
        if k in facts: raise Violation("editor.value-fact-duplicate", ":".join(x for x in k if x))
        if k not in wanted: raise Violation("editor.value-fact-unknown-target", ":".join(x for x in k if x))
        facts[k] = f
    missing = sorted(set(wanted) - set(facts), key=str)
    if missing: raise Violation("editor.value-fact-missing", ":".join(x for x in missing[0] if x))
    considered_subjects = set()
    for k in sorted(wanted, key=lambda t: (t[0], t[1] or "", t[2])):
        f = facts[k]; wire_value, scope, about = wanted[k]; label = ":".join(x for x in k if x)
        if f["wireValue"] != wire_value: raise Violation("editor.value-fact-wire-mismatch", label)
        expected = sorted(i for i, cl in claims.items() if cl["status"] == "asserted" and cl["subject"]["nodeId"] in scope and cl["subject"]["field"] == FACT_CLAIM_FIELD[k[2]])
        if sorted(f["claimsConsidered"]) != expected or len(set(f["claimsConsidered"])) != len(f["claimsConsidered"]): raise Violation("editor.claims-unaccounted", label)
        considered_subjects |= {claims[i]["subject"]["nodeId"] for i in expected}
        if "claimIds" in f["basis"]:
            ids = f["basis"]["claimIds"]
            if not set(ids) <= set(expected) or len({claims[i]["value"] for i in expected}) != 1 or claims[ids[0]]["value"] != f["wireValue"]:
                raise Violation("editor.value-fact-basis-invalid", label)
        else: c23._decided_about(f["basis"]["decisionRef"], known, snapshot, about)

    # Node accounts: every closure node once, each with an account its zone allows.
    accounts = {}
    for x in b["nodeAccounts"]:
        if x["nodeId"] in accounts: raise Violation("editor.node-accounts-mismatch", x["nodeId"])
        accounts[x["nodeId"]] = x
    if set(accounts) != inside: raise Violation("editor.node-accounts-mismatch", endpoint)
    named_linear = set()
    for nid in sorted(accounts):
        x = accounts[nid]
        if x["account"] not in ZONE_ACCOUNTS[zone[nid]]: raise Violation("editor.node-account-invalid", nid)
        if x["account"] == "claim-considered" and nid not in considered_subjects: raise Violation("editor.node-account-invalid", nid)
        if ("graphNodes" in x) != (x["account"] == "represented-by-graph"): raise Violation("editor.node-account-invalid", nid)
        if x["account"] == "represented-by-graph":
            if "decisionRef" not in x: raise Violation("editor.node-account-invalid", nid)
            c23._decided_about(x["decisionRef"], known, snapshot, nid)
            named = set()
            for g in x["graphNodes"]:
                hit = [k for k in dep_nodes if (k[0][0], k[1]) == (g["graphId"], g["nodeId"])]
                if not hit: raise Violation("editor.node-account-invalid", nid)
                named.add(hit[0])
            linear = {k for k in named if next(n for n in graphs[k[0]]["nodes"] if n["nodeId"] == k[1])["op"] == "linear"}
            if nid in scaled:
                if not linear: raise Violation("editor.scale-not-represented", nid)
                named_linear |= linear
        elif "decisionRef" in x: raise Violation("editor.node-account-invalid", nid)

    # Scale applied twice: a source reading a node the product already scales must be already-engineered, and no
    # linear node fed by it may stand unless an account of a scaled node after the read names it.
    for sid, nid in sorted(binding.items()):
        if nid not in scaled: continue
        src = by_id[sid]
        if src["inputStage"] != "already-engineered": raise Violation("editor.scale-applied-twice", nid)
        for k in sorted(dep_nodes):
            n = next(x for x in graphs[k[0]]["nodes"] if x["nodeId"] == k[1])
            if n["op"] == "linear" and _key({"id": src["id"], "version": src["version"]}) in upstream[k] and k not in named_linear:
                raise Violation("editor.scale-applied-twice", f"{k[0][0]}:{k[1]}")

    hooked = hook({"accounts": accounts, "zone": zone, "dep_nodes": dep_nodes, "graphs": graphs, "mapping": m, "sources": sources,
                   "result": result, "binding": binding, "claims": claims, "scale_claims": scale_claims}) if hook else {}

    risky = c23.risky_contained(snapshot, endpoint, inside); listed = [x["nodeId"] for x in b["containedNodes"]]
    if sorted(listed) != risky or len(set(listed)) != len(listed): raise Violation("editor.contained-mismatch", endpoint)
    for x in b["containedNodes"]:
        if x["involvement"] != "not-in-value": continue
        if "decisionRef" not in x: raise Violation("editor.contained-claim-invalid", x["nodeId"])
        c23._decided_about(x["decisionRef"], known, snapshot, x["nodeId"])
        for e in sb["referenceEdges"]:
            if e["owner"]["nodeId"] == x["nodeId"] and e.get("access") == "write" and (e["resolution"] != "resolved" or e["targetNodeId"] in inside):
                raise Violation("editor.contained-claim-invalid", x["nodeId"])
    writes = c23.inbound_writes(snapshot, inside)
    if sorted(b["inboundWrites"]) != writes or len(set(b["inboundWrites"])) != len(b["inboundWrites"]): raise Violation("editor.inbound-writes-mismatch", endpoint)

    holders = policy_holders if policy_holders is not None else {name: {f: m for f in fs} for name, fs in c23.POLICY_FIELDS.items()}
    for name, p in b["policies"].items():
        if name == "selection" and p["status"] not in selection_statuses: raise Violation("editor.policy-invalid", name)
        if name == "condition" and p["status"] not in c23.CONDITION_ALLOWED: raise Violation("editor.policy-invalid", name)
        if p["status"] == "referenced":
            if p["field"] not in holders[name]: raise Violation("editor.policy-invalid", name)
            if p["field"] not in holders[name][p["field"]]: raise Violation("editor.policy-reference-missing", name)

    fit = b["businessFit"]
    if fit["status"] != "unknown":
        if "decisionRef" not in fit: raise Violation("editor.business-fit-overclaimed", fit["status"])
        if fit["status"] == "confirmed": c23._decided_about(fit["decisionRef"], known, snapshot, endpoint)
        else:
            d = ii._decision(fit["decisionRef"], known)
            if not ii._about(d, snapshot, endpoint): raise Violation("editor.decision-endpoint-mismatch", d["id"])
    if fit["status"] == "confirmed" and meaning["businessStatus"] != "confirmed": raise Violation("editor.business-fit-overclaimed", meaning["businessStatus"])

    static = {"type": "match" if out_type == member["valueType"] else "mismatch", "unit": "match" if m["outputUnit"] == member["unit"] else "mismatch"}
    blockers = [f"closure:{x['code']}:{x['ref']}" for x in computed["reasons"]]
    blockers += [f"{k}:{ref}" for k, ref in interpretation_closure.conversion_blockers(computed)]
    blockers += [f"contained:{x['involvement']}:{x['nodeId']}" for x in b["containedNodes"] if x["involvement"] != "not-in-value"]
    blockers += [f"inbound-write:{e}" for e in writes]
    blockers += [f"node-not-represented:{n}" for n in sorted(accounts) if accounts[n]["account"] == "not-represented"]
    blockers += [f"policy:{n}:{p['status']}" for n, p in sorted(b["policies"].items()) if p["status"] in ("unsupported", "unknown")]
    blockers += [f"static-fit:{k}:{v}" for k, v in sorted(static.items()) if v == "mismatch"]
    blockers += list(pre_loss_blockers) + list(hooked.get("pre", ()))
    if b["interpretationLoss"] == "none" and blockers: raise Violation("editor.loss-overclaimed", blockers[0])
    if fit["status"] != "confirmed": blockers.append(f"business-fit:{fit['status']}")
    if b["interpretationLoss"] != "none": blockers.append(f"interpretation-loss:{b['interpretationLoss']}")
    blockers += list(hooked.get("post", ()))
    blockers.append("virtual-equivalence-not-run")
    return {"closure": computed["completeness"], "zones": {z: sorted(n for n in zone if zone[n] == z) for z in ("input", "after-read", "before-read")},
            "staticFit": static, "businessContextFit": fit["status"], "contextStatus": meaning["businessStatus"],
            "interpretationLoss": b["interpretationLoss"], "virtualEquivalence": "not-run", "blockers": blockers, **(extra or {}), **hooked.get("extra", {})}
