"""Seven more stations of the assembly line as approved equipment, on top of the four shops: the doors come off, glass, marriage,
wheels, fluids, the doors go back on, and the station where the doors are worked on while they are off. The new stations have no
signal and no target instance; the execution system says what was done there. Each has its prim in an approved scene."""
import base64,copy,hashlib,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server
import test_attribution_rule as base,test_shop_equipment as shops
from test_attribution_rule import publish,edit,case_bundle
from test_scene_binding import Parity as SceneParity
BUNDLE=R/'fixtures/scene-binding/assembly-bundle'
STATIONS=[('trim-doors-off','Doors off','WORKCELL_6','line2'),('glass-cell','Glass cell','WORKCELL_6','line2'),('marriage','Marriage','WORKCELL_6','line2'),
 ('wheel-station','Wheel station','WORKCELL_6','line2'),('fluid-fill','Fluid fill','WORKCELL_6','line2'),('doors-on','Doors on','WORKCELL_6','line2'),
 ('door-line','Door line','PRODUCTIONLINE_5','synthetic-site'),('door-station1','Door station 1','WORKCELL_6','door-line')]
HIERARCHY='1.3.0'
# The new prims of the scene of line 2, and the scene of the door line, which is approved by itself.
LINE={'trim-doors-off':'/World/Line2/TrimDoorsOff','glass-cell':'/World/Line2/GlassCell','marriage':'/World/Line2/Marriage','wheel-station':'/World/Line2/WheelStation',
 'fluid-fill':'/World/Line2/FluidFill','doors-on':'/World/Line2/DoorsOn'}
DOORS=('door-line','door-line',{'door-station1':'/DoorLine/Station1'})
VERSIONS={'line2-attribution':HIERARCHY,'line2-impact':HIERARCHY,'line2-cell':HIERARCHY,'pbs-exit':'1.2.0'}  # what names the hierarchy gets a version of its own
def state():
 """The workspace with the four shops, extended by eight rows of the register."""
 s=shops.state();register=s['hierarchyEvidence'][0];rows=base64.b64decode(register['bytesBase64']).decode();first=len(rows.splitlines())+1
 raw=(rows+''.join(','.join(row)+'\n' for row in STATIONS)).encode()
 register.update(version=HIERARCHY,label='Synthetic plant register, four shops and the whole assembly line',bytesBase64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest(),
  scope=register['scope']+[e for e,*_ in STATIONS])
 h=s['equipmentHierarchies'][0];h.update(version=HIERARCHY,label='Synthetic plant, four shops, painted body store and the whole assembly line')
 for n,(e,label,level,parent) in enumerate(STATIONS,first):
  s['equipment'].append({'id':e,'label':label})
  h['nodes'].append({'equipmentInstanceId':e,'label':label,'equipmentLevel':level,'parentEquipmentInstanceId':parent,'evidenceRefs':[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}}]})
 for section in ('attributionRules','impactRules','sceneBindings'):
  for d in s[section]:
   d['version']=VERSIONS.get(d['id'],'1.1.0')
   if 'equipmentRef' in d:d['equipmentRef']['version']=HIERARCHY
   if 'attributionRuleRef' in d:d['attributionRuleRef']['version']=VERSIONS.get(d['attributionRuleRef']['id'],'1.1.0')
 cite={n['equipmentInstanceId']:n['evidenceRefs'][0] for n in h['nodes']};rows=lambda prims:[{'primPath':p,'equipmentInstanceId':e} for e,p in prims.items()]
 line=next(d for d in s['sceneBindings'] if d['id']=='line2-cell');id,root,prims=DOORS
 s['sceneBindings'].append({**copy.deepcopy(line),'id':id,'version':'1.0.0','scopeRoot':root,'prims':rows(prims),'evidenceRefs':[cite[e] for e in prims]})
 line['prims']+=rows(LINE);line['evidenceRefs']+=[cite[e] for e in LINE]
 return s
def built(folder):return publish(state(),folder,sets=shops.SETS,id='assembly-equipment-fixture')
def named(folder,id):return next(folder+'/'+p.name for p in sorted((BUNDLE/folder).glob('*.json')) if base.load(p)['id']==id)
CASES=[('two stations at one prim','scene-bindings','line2-cell',lambda d:d['prims'][-1].update(primPath=d['prims'][-2]['primPath']),'scene-binding.duplicate-prim'),
 ('a station of the door line in the scene of line 2','scene-bindings','line2-cell',lambda d:d['prims'][0].update(equipmentInstanceId='door-station1'),'scene-binding.outside-scope'),
 ('a station the hierarchy does not hold','attribution-rules','line2-attribution',lambda d:d['stations'].append('synthetic-site:line2:doors-off'),'attribution.station-unresolved')]
class Assembly(unittest.TestCase):
 def test_the_workspace_exports_the_fixture(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   _,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_the_equipment_before_is_unchanged(self):
  before,after=(base.load(b/'hierarchy/0.json')['nodes'] for b in (shops.BUNDLE,BUNDLE))
  self.assertEqual(after[:len(before)],before);self.assertEqual([(n['equipmentInstanceId'],n['label'],n['equipmentLevel'],n['parentEquipmentInstanceId']) for n in after[len(before):]],STATIONS)
 def test_rules_and_the_other_scenes_change_only_in_the_versions(self):
  def plain(d):
   d=copy.deepcopy(d);d['version']=''
   for ref in ('equipmentRef','attributionRuleRef'):
    if ref in d:d[ref]['version']=''
   return d
  for folder in ('attribution-rules','impact-rules','scene-bindings'):
   old,new=({base.load(p)['id']:base.load(p) for p in (b/folder).glob('*.json')} for b in (shops.BUNDLE,BUNDLE))
   if folder=='scene-bindings':
    del new['door-line'];line,was=new.pop('line2-cell'),old.pop('line2-cell');n=len(was['prims'])
    self.assertEqual(plain({**line,'prims':line['prims'][:n],'evidenceRefs':line['evidenceRefs'][:n]}),plain(was))
   self.assertEqual({i:plain(d) for i,d in new.items()},{i:plain(d) for i,d in old.items()});self.assertTrue(all(new[i]['version']!=old[i]['version'] for i in old))
 def test_every_new_station_has_one_prim(self):
  tables={d['id']:d for d in (base.load(p) for p in (BUNDLE/'scene-bindings').glob('*.json'))};before={p['equipmentInstanceId'] for d in tables.values() for p in d['prims']}-{e for e,*_ in STATIONS}
  self.assertEqual(before,{p['equipmentInstanceId'] for f in (shops.BUNDLE/'scene-bindings').glob('*.json') for p in base.load(f)['prims']})
  self.assertEqual({p['equipmentInstanceId']:p['primPath'] for i in ('line2-cell','door-line') for p in tables[i]['prims'] if p['equipmentInstanceId'] not in before},{**LINE,**DOORS[2]})
  self.assertEqual([tables[i]['scopeRoot'] for i in ('line2-cell','door-line')],['line2','door-line'])
class Parity(SceneParity):
 """The same verdict from Tyr and from Bifrost's gate."""
 test_an_older_proposal_cannot_list_the_table=None
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,folder,id,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,edit(named(folder,id),mutate)),[code])
if __name__=='__main__':unittest.main()
