"""The shops before the assembly line as approved equipment: a press, a weld cell with four robots, a paint booth and an oven,
in the hierarchy the line and the paint buffer already have. The weld cell gets an attribution rule and an impact rule of its
own, so that an incident of one robot can be judged by when that robot was running and which body was in the cell."""
import base64,copy,hashlib,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server
import test_attribution_rule as base,test_pbs_equipment as pbs
from test_attribution_rule import publish,edit,case_bundle,string_source
from test_scene_binding import Parity as SceneParity
BUNDLE=R/'fixtures/scene-binding/shops-bundle'
ROBOTS=tuple('weld-robot'+str(n) for n in range(1,5))
SHOPS=[('press-line','Press line','PRODUCTIONLINE_5','synthetic-site'),('press-cell','Press cell','WORKCELL_6','press-line'),('press1','Press 1','WORKUNIT_11','press-cell'),
       ('body-line','Body line','PRODUCTIONLINE_5','synthetic-site'),('weld-cell','Weld cell','WORKCELL_6','body-line'),*((e,'Weld robot '+e[-1],'WORKUNIT_11','weld-cell') for e in ROBOTS),
       ('paint-line','Paint line','PRODUCTIONLINE_5','synthetic-site'),('paint-booth','Paint booth','WORKCELL_6','paint-line'),('paint-oven','Paint oven','WORKCELL_6','paint-line')]
CELL='synthetic-site:body-line:weld-cell'
HIERARCHY='1.2.0'
# One scene for each shop, approved by itself: table, scope root and the prims in it. A line has no prim of its own, like line 2.
SCENES=[('press-shop','press-line',{'press-cell':'/PressShop/Guard','press1':'/PressShop/Press1'}),
 ('body-shop','body-line',{'weld-cell':'/BodyShop/Cell',**{e:'/BodyShop/Robot'+e[-1] for e in ROBOTS}}),
 ('paint-shop','paint-line',{'paint-booth':'/PaintShop/Booth','paint-oven':'/PaintShop/Oven'})]
WELDED=('weld-cell',*ROBOTS)
SETS=(*base.SETS,*(e+'-mapping' for e in WELDED))
def running(s):
 """One Boolean per piece of equipment of the weld cell: is it working. The cell is a station; a robot is a model of its own."""
 pick=lambda section,id:copy.deepcopy(next(x for x in s[section] if x['id']==id))
 model=pick('semantics','station-model');cell=model['members'][0]
 s['semantics'].append(dict(model,id='robot-model',members=[dict(cell,semanticId='urn:bifrost:sem:Robot/Running',description='Robot is welding')]))
 for e in WELDED:
  name,own='Cell' if e=='weld-cell' else 'Robot'+e[-1],e+'-running'
  label=next(l for i,l,*_ in SHOPS if i==e);cite=[{'artifactId':'manual-'+own,'locator':{'kind':'text-line','line':1}}]
  s['connections'].append({'id':'plc-'+e,'label':'Weld cell controller','equipmentInstanceId':e,'accessProfileRef':'s7-1500-opcua-v1'})
  string_source(s,own,e,'plc-'+e,'Body/WeldCell/'+name+'.Running','Boolean')
  s['targets'].append(dict(pick('targets','station2'),id=e,equipmentInstanceId=e,label=label,semanticDefinitionRef={'id':'station-model' if e=='weld-cell' else 'robot-model','version':'1.0.0'},evidenceRefs=cite))
  m=pick('mappings','station2-mapping');m.update(id=e+'-mapping',equipmentInstanceId=e,targetInstanceRef={'id':e,'version':'1.0.0'})
  m['mappings'][0].update(mappingId=own,valueRef={'kind':'source','sourceRef':{'id':own,'version':'1.0.0'}},evidenceRefs=cite);s['mappings'].append(m)
def rules(s):
 """Which body was in the cell comes from the execution system; whether a robot worked comes from its own signal."""
 cite=[{'artifactId':'manual-weld-cell-running','locator':{'kind':'text-line','line':1}}];path=lambda e:CELL if e=='weld-cell' else CELL+':'+e
 line,impact=s['attributionRules'][0],s['impactRules'][0]
 rule={**copy.deepcopy(line),'id':'weld-attribution','version':'1.0.0','label':'Weld cell occupancy-join attribution','description':'Joins the running signals of the weld robots with the visits of bodies to the weld cell by event time.',
  'stations':[CELL],'members':[{'mappingSetRef':{'id':e+'-mapping','version':'1.0.0'},'mappingId':e+'-running','semanticId':'urn:bifrost:sem:'+('Station' if e=='weld-cell' else 'Robot')+'/Running','metric':'Running'} for e in WELDED],
  'activity':[{'equipmentPath':path(e),'memberRef':e+'-running','activeWhen':True} for e in WELDED],'identity':{'mode':'occupancy-join','crossCheck':'none'},'evidenceRefs':cite}
 s['attributionRules'].append(rule)
 s['impactRules'].append({**copy.deepcopy(impact),'id':'weld-impact','version':'1.0.0','label':'Weld robot incident impact','description':"Marks the bodies a weld robot worked on inside an incident's suspect interval.",
  'attributionRuleRef':{'id':'weld-attribution','version':'1.0.0'},'incidentScope':[path(e) for e in ROBOTS],'evidenceRefs':cite})
def state():
 """The workspace with the paint buffer, extended by twelve rows of the register. What names the hierarchy names its new version."""
 s=pbs.state();register=s['hierarchyEvidence'][0];rows=base64.b64decode(register['bytesBase64']).decode();first=len(rows.splitlines())+1
 raw=(rows+''.join(','.join(row)+'\n' for row in SHOPS)).encode()
 register.update(version=HIERARCHY,label='Synthetic plant register, four shops',bytesBase64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest(),scope=register['scope']+[e for e,*_ in SHOPS])
 h=s['equipmentHierarchies'][0];h.update(version=HIERARCHY,label='Synthetic plant, four shops and painted body store')
 for n,(e,label,level,parent) in enumerate(SHOPS,first):
  s['equipment'].append({'id':e,'label':label})
  h['nodes'].append({'equipmentInstanceId':e,'label':label,'equipmentLevel':level,'parentEquipmentInstanceId':parent,'evidenceRefs':[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}}]})
 for section,ref in (('attributionRules','equipmentRef'),('impactRules','attributionRuleRef')):
  rule=s[section][0];rule['version']=HIERARCHY;rule[ref]['version']=HIERARCHY
 for table,version in zip(s['sceneBindings'],('1.2.0','1.1.0')):table['version']=version;table['equipmentRef']['version']=HIERARCHY
 line={n['equipmentInstanceId']:n['evidenceRefs'][0] for n in h['nodes']}
 s['sceneBindings']+=[{**copy.deepcopy(s['sceneBindings'][0]),'id':id,'version':'1.0.0','scopeRoot':root,'prims':[{'primPath':p,'equipmentInstanceId':e} for e,p in prims.items()],
  'evidenceRefs':[line[e] for e in prims]} for id,root,prims in SCENES]
 running(s);rules(s);return s
def built(folder):return publish(state(),folder,sets=SETS,id='shops-equipment-fixture')
def named(folder,id):return next(folder+'/'+p.name for p in sorted((BUNDLE/folder).glob('*.json')) if base.load(p)['id']==id)
CASES=[('a robot that is not in the cell','impact-rules','weld-impact',lambda d:d['incidentScope'].__setitem__(0,'synthetic-site:press-line:press-cell:press1'),'impact.scope-containment'),
 ('a robot the hierarchy does not hold','attribution-rules','weld-attribution',lambda d:d['activity'][1].update(equipmentPath=CELL+':weld-robot9'),'attribution.activity-member'),
 ('a scene without one of its robots','scene-bindings','body-shop',lambda d:d['prims'].pop(1),'scene-binding.incomplete'),
 ('a booth in the scene of the weld cell','scene-bindings','body-shop',lambda d:d['prims'][0].update(equipmentInstanceId='paint-booth'),'scene-binding.outside-scope'),
 ("another robot's signal",'attribution-rules','weld-attribution',lambda d:d['activity'][1].update(memberRef='weld-robot2-running'),'attribution.activity-member')]
class Shops(unittest.TestCase):
 def test_the_workspace_exports_the_fixture(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   p,findings=built(Path(t)/'b');self.assertEqual(findings,[])
   self.assertEqual(sorted(e['id'] for e in p['files'] if e['kind'].endswith('-rule')),['line2-attribution','line2-impact','weld-attribution','weld-impact'])
   self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_the_equipment_before_the_shops_is_unchanged(self):
  before,after=(base.load(b/'hierarchy/0.json')['nodes'] for b in (pbs.BUNDLE,BUNDLE))
  self.assertEqual(after[:len(before)],before);self.assertEqual([(n['equipmentInstanceId'],n['label'],n['equipmentLevel'],n['parentEquipmentInstanceId']) for n in after[len(before):]],SHOPS)
 def test_the_scenes_hold_every_new_cell_and_unit_once(self):
  tables=[base.load(p) for p in sorted((BUNDLE/'scene-bindings').glob('*.json'))]
  self.assertEqual({t['id']:t['scopeRoot'] for t in tables},{'line2-cell':'line2','pbs-exit':'pbs',**{id:root for id,root,_ in SCENES}})
  self.assertEqual(sorted(p['equipmentInstanceId'] for t in tables if t['id'].endswith('-shop') for p in t['prims']),sorted(e for e,_,level,_ in SHOPS if level!='PRODUCTIONLINE_5'))
 def test_the_rules_of_the_line_change_only_in_what_names_the_hierarchy(self):
  for folder,id,ref in (('attribution-rules','line2-attribution','equipmentRef'),('impact-rules','line2-impact','attributionRuleRef')):
   before=base.load(pbs.BUNDLE/(folder+'/0.json'));after=base.load(BUNDLE/named(folder,id));before['version']=before[ref]['version']=HIERARCHY;self.assertEqual(after,before)
class Parity(SceneParity):
 """The same verdict from Tyr and from Bifrost's gate."""
 test_an_older_proposal_cannot_list_the_table=None
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,folder,id,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,edit(named(folder,id),mutate)),[code])
if __name__=='__main__':unittest.main()
