"""A line's workspace from its equipment register: one row per equipment, one type definition per kind of equipment.

    python backend/line_onboarding.py plan   --db line2.sqlite3 --setup line2/setup.json
    python backend/line_onboarding.py apply  --db line2.sqlite3 --setup line2/setup.json --plan-sha256 <from plan>
    python backend/line_onboarding.py submit --db line2.sqlite3 --id line2-1 --by <principal> [--bifrost-jar J --mapping-registry R]

It writes the documents an author would write by hand in the editor, and only those: store.save checks them as it checks
any other edit, and Bifrost approves them. Running it again compares with what it wrote last time. A document whose content
is the same keeps its version; one that was edited by hand since is refused, not overwritten; equipment that left the
register is taken out only with --remove. Nothing here talks to a device.

Register columns: equipmentInstanceId, label, equipmentLevel, parent, type (id@version), server, nodePrefix, overrides
(signal=node;...) and hold (why nothing is generated for the row yet). A row without a type is a place, not a machine.
A machine that lacks a signal of its type needs a type of its own: no value is made up for it.
"""
import argparse,base64,copy,csv,hashlib,json,re,sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/"scripts")]
from jsonschema import Draft202012Validator,FormatChecker
import validate_contracts as vc
import command_binding as cb
import server_certificate as sc
import server_certificates
import hierarchy_evidence
import sample_quality

COLUMNS=["equipmentInstanceId","label","equipmentLevel","parent","type","server","nodePrefix","overrides","hold"]
# Workspace section -> where a row keeps its id. Every row this module writes is recorded under section/id.
SECTIONS={"equipment":lambda r:r["id"],"connections":lambda r:r["id"],"sources":lambda r:r["definition"]["id"],"semantics":lambda r:r["id"],
          "hierarchyEvidence":lambda r:r["id"],"equipmentHierarchies":lambda r:r["id"],"serverCertificates":lambda r:r["id"],
          "targets":lambda r:r["id"],"mappings":lambda r:r["id"],"commandBindings":lambda r:r["id"]}
OPTIONAL=("hierarchyEvidence","equipmentHierarchies","serverCertificates","commandBindings")
FIRST="1.0.0"
MAX_BYTES=1_900_000  # what the editor's own requests can still carry back (2 MiB)
digest=sample_quality.digest
WELD_VERSION="2.33.0"  # the contract that has the units of a weld controller
def weld(unit):return unit.get("code") in ("kA","ms","kN")
ID=re.compile(r"[a-z][a-z0-9._-]{0,63}")
LEVELS=[l for l in vc.load(vc.ROOT/"contracts/2.23.0/equipment-hierarchy.schema.json")["properties"]["nodes"]["items"]["properties"]["equipmentLevel"]["enum"] if l!="OTHER_14"]

class Refused(ValueError):
    """Everything wrong with the input at once, one problem a line."""
    def __init__(self,problems):
        self.problems=list(problems);super().__init__("\n".join(self.problems))

def validator(name):return Draft202012Validator(vc.load(vc.ROOT/("editor-contracts/1.0.0/"+name+".schema.json")),format_checker=FormatChecker())

def bump(version):
    major,minor,_=version.split(".");return major+"."+str(int(minor)+1)+".0"

def read_setup(path):
    path=Path(path);setup=vc.load(path)
    problems=["setup: "+e.json_path+": "+e.message for e in validator("line-setup").iter_errors(setup)]
    if problems:raise Refused(problems)
    types={}
    for name in setup["types"]:
        t=vc.load(path.parent/name)
        bad=[name+": "+e.json_path+": "+e.message for e in validator("equipment-type").iter_errors(t)]
        if bad:problems+=bad;continue
        key=t["id"]+"@"+t["version"]
        if key in types:problems.append(name+": type "+key+" is given twice")
        signals=[s["id"] for s in t["signals"]];members={m["memberId"] for m in t["semanticDefinition"].get("members",[])}
        if len(set(signals))!=len(signals):problems.append(name+": a signal is given twice")
        if {s["memberId"] for s in t["signals"]}!=members or len(signals)!=len(members):problems.append(name+": signals and semantic members differ")
        method=t["workOrderMethod"]
        if method and not {method[k] for k in ("unitSignal","visitSignal","presentSignal")}<=set(signals):problems.append(name+": the Method's visit names a signal the type does not have")
        if method:
            visit={method[k] for k in ("unitSignal","visitSignal","presentSignal")}
            problems+=[name+": changedSignals names "+c+", which "+("decides whether the Method may run" if c in visit else "the type does not have") for c in method.get("changedSignals",[]) if c in visit or c not in signals]
        types[key]=t
    if problems:raise Refused(problems)
    return setup,types,(path.parent/setup["register"]["path"]).read_bytes(),{s["id"]:sc.der((path.parent/s["certificate"]["path"]).read_bytes()) for s in setup["servers"] if s["certificate"]}

def read_register(raw,setup,types):
    """The register's rows with their line numbers, or every row that cannot be used and why."""
    lines=raw.decode("utf-8-sig").splitlines();reader=csv.reader(lines);header=next(reader,[])
    if header!=COLUMNS:raise Refused(["register line 1: the columns must be "+",".join(COLUMNS)])
    rows,problems,seen={},[],{}
    servers={s["id"]:s for s in setup["servers"]}
    for cells in reader:
        n=reader.line_num;bad=lambda why:problems.append("register line "+str(n)+": "+why)
        if not any(cells):continue
        if len(cells)!=len(COLUMNS):bad("expected "+str(len(COLUMNS))+" cells, found "+str(len(cells)));continue
        r=dict(zip(COLUMNS,(c.strip() for c in cells)),line=n);i=r["equipmentInstanceId"]
        if i in rows:bad(i+" is also on line "+str(rows[i]["line"]));continue
        rows[i]=r;r["nodes"]={}
        if not ID.fullmatch(i):bad(repr(i)+" is not an id (lowercase letter, then letters, digits, . _ -)")
        if not r["label"]:bad(i+" has no label")
        if r["equipmentLevel"] not in LEVELS:bad(i+": equipmentLevel "+repr(r["equipmentLevel"])+" is not one of "+", ".join(LEVELS))
        if not r["type"]:
            if r["server"] or r["nodePrefix"] or r["overrides"] or r["hold"]:bad(i+" has no type but names a server, a node or a hold")
            continue
        if r["type"] not in types:bad(i+": type "+r["type"]+" is not in the setup");continue
        if r["server"] not in servers:bad(i+": server "+repr(r["server"])+" is not in the setup");continue
        if not r["nodePrefix"] and not r["hold"]:bad(i+": nodePrefix is empty");continue
        t=types[r["type"]];nodes={s["id"]:r["nodePrefix"]+s["nodeSuffix"] for s in t["signals"]}
        for part in filter(None,(p.strip() for p in r["overrides"].split(";"))):
            signal,_,node=part.partition("=")
            if signal not in nodes or not node:bad(i+": override "+repr(part)+" is not <signal of "+r["type"]+">=<node>");continue
            nodes[signal]=node
        r["nodes"]=nodes
        if r["hold"]:continue
        if vc.PROFILES.get(servers[r["server"]]["accessProfileRef"])!="opcua-node":bad(i+": server "+r["server"]+" is not read over OPC UA")
        method=t["workOrderMethod"]
        if method and not setup["command"]:bad(i+": "+r["type"]+" has a Method but the setup names no command edge")
        if method and not servers[r["server"]]["certificate"]:bad(i+": "+r["type"]+" has a Method but server "+r["server"]+" has no certificate")
        for signal,node in list(nodes.items())+([("method",r["nodePrefix"]+method["methodSuffix"])] if method else []):
            other=seen.setdefault((r["server"],node),(i,signal,n))
            if other!=(i,signal,n):bad(i+" "+signal+" reads the node of "+other[0]+" "+other[1]+" on line "+str(other[2]))
    for i,r in rows.items():
        if r["parent"] and r["parent"] not in rows:problems.append("register line "+str(r["line"])+": parent "+r["parent"]+" is not in the register")
    if not any(r["type"] and not r["hold"] for r in rows.values()):problems.append("register: no equipment to generate")
    if problems:raise Refused(problems)
    return rows

def generate(setup,types,raw,certificates,rows,before,retired):
    """{section/id: row}. `before` holds what the workspace has under the same keys: equal content keeps its version.
    `retired` holds the last version of what was taken out: equipment that comes back does not reuse a number."""
    out={}
    def put(section,row,versioned=None,kept=()):
        """versioned: the dict in `row` that carries the version. kept: fields that keep their old value when nothing else changed."""
        doc=row if versioned is None else row[versioned];key=section+"/"+SECTIONS[section](row);old=before.get(key)
        if old is not None:
            was=old if versioned is None else old[versioned]
            same=copy.deepcopy(row);(same if versioned is None else same[versioned])["version"]=was["version"]
            for k in kept:same[k]=old[k]
            if same==old:out[key]=old;return was
            doc["version"]=bump(was["version"])
        elif key in retired:doc["version"]=bump(retired[key])
        out[key]=row;return doc
    ref=lambda d:{"id":d["id"],"version":d["version"]}
    servers={s["id"]:s for s in setup["servers"]};machines=[r for r in rows.values() if r["type"] and not r["hold"]]
    for r in rows.values():out["equipment/"+r["equipmentInstanceId"]]={"id":r["equipmentInstanceId"],"label":r["label"]}
    common={"origin":setup["origin"],"product":None,"reviewer":setup["reviewer"]}
    register=put("hierarchyEvidence",dict(common,id=setup["streamId"]+"-register",version=FIRST,label="Equipment register",format="csv",capturedAt=setup["register"]["capturedAt"],
        scope=list(rows),sha256=hashlib.sha256(raw).hexdigest(),bytesBase64=base64.b64encode(raw).decode()),kept=("capturedAt",))
    hierarchy=put("equipmentHierarchies",{"kind":"equipment-hierarchy","schemaVersion":"2.23.0","id":setup["hierarchyId"],"version":FIRST,"label":setup["label"],
        "levelVocabulary":"opc-10030-1.00-isa95-equipment-element-level-enum","evidenceRefs":[],
        "nodes":[{"equipmentInstanceId":i,"label":r["label"],"equipmentLevel":r["equipmentLevel"],"parentEquipmentInstanceId":r["parent"] or None,
                  "evidenceRefs":[{"artifactId":hierarchy_evidence.PREFIX+register["id"],"locator":{"kind":"text-line","line":r["line"]}}]} for i,r in rows.items()]})
    ends={}
    for s in setup["servers"]:
        scope=[r["equipmentInstanceId"] for r in machines if r["server"]==s["id"]]
        if s["certificate"] and scope:
            der=certificates[s["id"]];thumbprint,uri=server_certificates.derive(der)
            c=put("serverCertificates",dict(common,id=s["id"],version=FIRST,label=s["label"],capturedAt=s["certificate"]["capturedAt"],scope=scope,
                sha256=hashlib.sha256(der).hexdigest(),bytesBase64=base64.b64encode(der).decode()),kept=("capturedAt",))
            ends[s["id"]]={"applicationUri":uri,"certificates":[{"thumbprintSha1":thumbprint,"certificateRef":{"id":sc.PREFIX+c["id"],"version":c["version"]}}]}
    for r in machines:
        t,s,i=types[r["type"]],servers[r["server"]],r["equipmentInstanceId"];uri=s["namespaceUri"]
        model=t["semanticDefinition"];key="semantics/"+model["id"]
        if out.setdefault(key,model)!=model:raise Refused(["types: two types give semantic definition "+model["id"]+" different content"])
        connection={"id":s["id"]+"-"+i,"label":s["label"],"equipmentInstanceId":i,"accessProfileRef":s["accessProfileRef"]}
        out["connections/"+connection["id"]]=connection
        members={m["memberId"]:m for m in model["members"]};mappings,sources=[],{}
        for g in t["signals"]:
            node=r["nodes"][g["id"]];source=i+"-"+g["id"];evidence=[{"artifactId":"manual-"+source,"locator":{"kind":"text-line","line":1}}]
            # The note repeats the row, not its line number or the file's hash: a row that did not change stays the same evidence.
            note="Equipment register, "+i+": type "+r["type"]+", server "+s["id"]+", node "+node+". "+r["type"]+" "+g["id"]+": "+t["evidence"]
            d=put("sources",{"definition":{"kind":"source-definition","schemaVersion":WELD_VERSION if weld(g["unit"]) else "2.27.0" if g["valueType"]=="String" else "2.7.0","id":source,"version":FIRST,"equipmentInstanceId":i,
                "connectionProfileRef":connection["id"],"accessProfileRef":s["accessProfileRef"],"status":"ready","rawAddressText":"nsu="+uri+";s="+node,"addressRadix":None,
                "access":{"kind":"opcua-node","namespaceUri":uri,"identifierType":"string","identifier":node},"rawRepresentation":{"mode":"typed","valueType":g["valueType"]},
                "inputStage":g["inputStage"],"unit":g["unit"],"evidenceRefs":evidence,"viewOf":None,"sourceKind":"plc","accessMode":"read"},
                "note":note,"origin":setup["origin"],"capturedAt":setup["register"]["capturedAt"]},"definition",("capturedAt",))
            sources[g["id"]]=source
            mappings.append({"mappingId":source,"valueRef":{"kind":"source","sourceRef":ref(d)},"memberPath":[{"kind":"member","memberId":g["memberId"]}],"transform":g["transform"],
                "outputUnit":members[g["memberId"]]["unit"],"invalidValuePolicy":"bad-quality","evidenceRefs":evidence,"temporalPolicy":t["temporalPolicy"]|({"maxAgeMs":g["maxAgeMs"]} if "maxAgeMs" in g else {})})
        target=put("targets",{"kind":"target-instance","schemaVersion":"2.0.0","id":i,"version":FIRST,"equipmentInstanceId":i,"label":r["label"],"semanticDefinitionRef":ref(model),"evidenceRefs":mappings[0]["evidenceRefs"]})
        mapping=put("mappings",{"kind":"mapping-set","schemaVersion":WELD_VERSION if any(weld(m["outputUnit"]) for m in mappings) else "2.12.0","id":i+"-mapping","version":FIRST,"equipmentInstanceId":i,"targetInstanceRef":ref(target),"mappings":mappings})
        m=t["workOrderMethod"]
        if m:
            node="nsu="+uri+";s="+r["nodePrefix"];command=setup["command"];changed=m.get("changedSignals")
            effects={"effects":{"mappingSetRef":ref(mapping),"mappingIds":[sources[c] for c in changed]}} if changed else {}
            put("commandBindings",{"kind":cb.KIND,"schemaVersion":cb.EFFECTS_VERSION if changed else cb.WORK_ORDER_VERSION,"id":i+"-work-order","version":FIRST,"equipmentRef":dict(ref(hierarchy),equipmentInstanceId=i),
                "command":{"group":command["group"],"edge":command["edge"]},"method":{"objectNodeId":node+m["objectSuffix"],"methodNodeId":node+m["methodSuffix"],"callForm":m["callForm"]},
                "endpointRef":ends[s["id"]],"workOrder":{"issuer":command["workOrderIssuer"]},
                "visit":{"mappingSetRef":ref(mapping),"unitMappingId":sources[m["unitSignal"]],"visitMappingId":sources[m["visitSignal"]],"presentMappingId":sources[m["presentSignal"]]},**effects,
                "maxValiditySeconds":m["maxValiditySeconds"],"evidenceRefs":[{"artifactId":"manual-"+sources[m["unitSignal"]],"locator":{"kind":"text-line","line":1}}]})
    return out

def flat(state):return {s+"/"+key(r):r for s,key in SECTIONS.items() for r in state.get(s,[])}

def machine(key,row):
    """The equipment a generated row belongs to, or None for what the line shares."""
    d=row.get("definition",row)
    return d.get("equipmentInstanceId") or (d["equipmentRef"]["equipmentInstanceId"] if "equipmentRef" in d else None)

def unversioned(row):
    """A row without any version in it: what is left is what the equipment does."""
    if isinstance(row,dict):return {k:unversioned(v) for k,v in row.items() if k!="version"}
    return [unversioned(v) for v in row] if isinstance(row,list) else row

def candidate(state,record,setup,types,raw,certificates,remove=False):
    """(new workspace, new record, report). record: what the last apply wrote, or None."""
    now=flat(state);written=(record or {"rows":{}})["rows"];known=(record or {}).get("types",{});retired=dict((record or {}).get("retired",{}))
    problems=["type "+k+" changed without a new version" for k,t in types.items() if known.get(k,digest(t))!=digest(t)]
    if record and record["streamId"]!=setup["streamId"]:problems.append("this workspace holds line "+record["streamId"]+", not "+setup["streamId"])
    problems+=[k+": edited by hand since the last run" for k,sha in written.items() if k not in now or digest(now[k])!=sha]
    rows=read_register(raw,setup,types)
    new=generate(setup,types,raw,certificates,rows,{k:now[k] for k in written if k in now},retired)
    problems+=[k+": already in the workspace, and not written from the register" for k in new if k in now and k not in written]
    if state.get("equipmentHierarchies") and not any(k.startswith("equipmentHierarchies/") for k in written):problems.append("the workspace already has a hand-written hierarchy")
    old_semantics={k:now[k] for k in written if k.startswith("semantics/") and k in now}
    problems+=[k+": changed without a new version" for k,d in old_semantics.items() if k in new and new[k]!=d and new[k]["version"]==d["version"]]
    gone=[k for k in written if k not in new]
    lost=sorted({machine(k,now[k]) for k in gone if k in now and machine(k,now[k])}|{k.split("/",1)[1] for k in gone if k.startswith("equipment/")})
    if lost and not remove:problems.append("no longer generated: "+", ".join(lost)+" (repeat with --remove to take them out)")
    if problems:raise Refused(problems)
    out=copy.deepcopy(state)
    for s,key in SECTIONS.items():
        hand=[r for r in state.get(s,[]) if s+"/"+key(r) not in written];made=sorted((r for k,r in new.items() if k.startswith(s+"/")),key=key)
        if s=="equipment":made=[new["equipment/"+i] for i in rows]
        if hand or made or s not in OPTIONAL:out[s]=hand+made
        else:out.pop(s,None)
    for k in gone:
        d=now[k].get("definition",now[k])
        if "version" in d:retired[k]=d["version"]
    for k in new:retired.pop(k,None)
    size=len(json.dumps(out,ensure_ascii=False).encode())
    big=[s+" "+str(len(out.get(s,[])))+" of "+str(limit) for s,limit in (("sources",1000),("equipment",1000),("commandBindings",256)) if len(out.get(s,[]))>limit]
    if size>MAX_BYTES:big.append("workspace "+str(size)+" of "+str(MAX_BYTES)+" bytes")
    if big:raise Refused(["the line is too large for one workspace, split it: "+", ".join(big)])
    machines=[i for i,r in rows.items() if r["type"] and not r["hold"]];state_of={}
    for i in machines:
        mine={k:r for k,r in new.items() if k!="equipment/"+i and machine(k,r)==i};before={k:now.get(k) for k in mine}
        state_of[i]="new" if not any(before.values()) else "unchanged" if mine==before and not any(machine(k,now[k])==i for k in gone if k in now) else "references" if unversioned(mine)==unversioned(before) else "changed"
    groups={g:[i for i in machines if state_of[i]==g] for g in ("new","changed","references")}
    report={"streamId":setup["streamId"],"machines":len(machines),**groups,"unchanged":sum(v=="unchanged" for v in state_of.values()),"removed":lost,
            "held":{i:r["hold"] for i,r in rows.items() if r["hold"]},"overridden":[i for i in machines if rows[i]["overrides"]],
            "changesUndeclared":sorted({rows[i]["type"] for i in machines if (m:=types[rows[i]["type"]]["workOrderMethod"]) and not m.get("changedSignals")}),"workspaceBytes":size,"identical":out==state}
    return out,{"streamId":setup["streamId"],"rows":{k:digest(r) for k,r in new.items()},"types":{**known,**{k:digest(t) for k,t in types.items()}},"retired":retired},report

def init(c):c.execute("CREATE TABLE IF NOT EXISTS line_onboarding (revision INTEGER PRIMARY KEY, body TEXT NOT NULL)")
def insert(c,record,revision):c.execute("INSERT INTO line_onboarding VALUES (?,?)",(revision,json.dumps(record,ensure_ascii=False)))

def load(store):
    with store.connect() as c:
        revision,body=c.execute("SELECT revision,body FROM workspace WHERE id=1").fetchone()
        row=c.execute("SELECT body FROM line_onboarding ORDER BY revision DESC LIMIT 1").fetchone()
    return revision,json.loads(body),json.loads(row[0]) if row else None

def plan(store,setup_path,remove=False,check=True):
    """What apply would write, checked the way saving checks it: a plan that is given can be applied. A new workspace is first brought to version 2, which an empty one can be without choices."""
    import server
    revision,state,record=load(store)
    if state==server.EMPTY:state={**state,"workspaceVersion":server.v2.VERSION,"targets":[],"graphs":[]}
    elif not server.v2.is_v2(state):raise Refused(["the workspace is version 1: migrate it in the editor first"])
    out,new_record,report=candidate(state,record,*read_setup(setup_path),remove=remove)
    if check:server.check_state(out)
    report.update(revision=revision,planSha256=digest({"revision":revision,"workspace":out}));return out,new_record,report

def apply(store,setup_path,plan_sha256,remove=False):
    out,record,report=plan(store,setup_path,remove,check=False)  # store.save checks the same state
    if report["planSha256"]!=plan_sha256:raise Refused(["the plan changed: plan again"])
    if report["identical"]:return dict(report,saved=False)
    revision=report["revision"]
    if load(store)[1].get("workspaceVersion") is None:revision=store.migrate(revision,{})["revision"]
    saved=store.save(revision,out,onboarding=record)
    return dict(report,saved=True,revision=saved["revision"],findings=saved["findings"])

def submit(store,id,by,adapter):
    import publication,server
    revision,state,record=load(store)
    if record is None:raise Refused(["nothing was applied from a register yet"])
    r=publication.export(store,{"revision":revision,"id":id,"streamId":record["streamId"],"proposedBy":by,"mappingSetIds":[m["id"] for m in state["mappings"]],"includeWrites":False},server.Conflict,server.build_package,adapter)
    return {k:r[k] for k in ("id","streamId","path","proposalSha256","bundleSha256","preflightFindings")}

def main(argv=None):
    import publication,server
    p=argparse.ArgumentParser(description="A line's workspace from its equipment register");sub=p.add_subparsers(dest="verb",required=True)
    for verb in ("plan","apply","submit"):
        q=sub.add_parser(verb);q.add_argument("--db",type=Path,required=True)
        if verb=="submit":
            q.add_argument("--id",required=True);q.add_argument("--by",required=True);q.add_argument("--bifrost-jar",type=Path);q.add_argument("--mapping-registry",type=Path)
        else:
            q.add_argument("--setup",type=Path,required=True);q.add_argument("--remove",action="store_true",help="take out equipment the register no longer generates")
        if verb=="apply":q.add_argument("--plan-sha256",required=True)
    a=p.parse_args(argv);store=server.Store(a.db)
    try:
        if a.verb=="plan":result=plan(store,a.setup,a.remove)[2]
        elif a.verb=="apply":result=apply(store,a.setup,a.plan_sha256,a.remove)
        else:result=submit(store,a.id,a.by,publication.Adapter(a.bifrost_jar,a.mapping_registry))
    except (ValueError,OSError,server.Conflict) as e:
        print(str(e),file=sys.stderr);return 1
    print(json.dumps(result,ensure_ascii=False,indent=1));return 0

if __name__=="__main__":raise SystemExit(main())
