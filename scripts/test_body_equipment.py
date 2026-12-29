"""The whole press and body lines as approved equipment: blanking and the press, the underbody cell where a car gets its id, two side
cells, the framing cell with its robots, the closure cell and the body check. Cars are scanned from the framing cell on, and an
order may give a program to each framing robot."""
import base64,copy,hashlib,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,station_use as su
import test_attribution_rule as base,test_paint_equipment as paint,test_shop_equipment as shops
from test_attribution_rule import publish,edit,case_bundle
from test_scene_binding import Parity as SceneParity
BUNDLE=R/'fixtures/scene-binding/body-bundle'
STATIONS=[('blanking-cell','Blanking cell','WORKCELL_6','press-line'),('underbody-cell','Underbody cell','WORKCELL_6','body-line'),
 ('side-lh-cell','Left side cell','WORKCELL_6','body-line'),('side-rh-cell','Right side cell','WORKCELL_6','body-line'),
 ('closure-cell','Closure cell','WORKCELL_6','body-line'),('body-inspect','Body inspection','WORKCELL_6','body-line')]
HIERARCHY='1.6.0'
VERSIONS={'line2-attribution':HIERARCHY,'line2-impact':HIERARCHY,'line2-cell':HIERARCHY,'pbs-exit':'1.5.0','eol-line':'1.2.0','paint-line':'1.1.0'}
SCENES={'press-line':{'blanking-cell':'/PressLine/Blanking','press-cell':'/PressLine/Guard','press1':'/PressLine/Press1'},
 'body-line':{'underbody-cell':'/BodyLine/Underbody','side-lh-cell':'/BodyLine/SideLeft','side-rh-cell':'/BodyLine/SideRight','weld-cell':'/BodyLine/Framing',
  **{e:'/BodyLine/Framing/Robot'+e[-1] for e in shops.ROBOTS},'closure-cell':'/BodyLine/Closure','body-inspect':'/BodyLine/Inspect'}}
BODY='synthetic-site:body-line:'
SCANNED=[BODY+s for s in ('weld-cell','closure-cell','body-inspect')]+paint.SCANNED
USE={**paint.USE,'scannedStations':SCANNED,'toolStations':[BODY+'weld-cell',*paint.USE['toolStations']]}
def state():
 """The workspace with the whole paint line, extended by six rows of the register, two scenes and a new station use."""
 s=paint.state();register=s['hierarchyEvidence'][0];rows=base64.b64decode(register['bytesBase64']).decode();first=len(rows.splitlines())+1
 raw=(rows+''.join(','.join(row)+'\n' for row in STATIONS)).encode()
 register.update(version=HIERARCHY,label='Synthetic plant register, the whole press, body and paint lines, the assembly line and the end of line',
  bytesBase64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest(),scope=register['scope']+[e for e,*_ in STATIONS])
 h=s['equipmentHierarchies'][0];h.update(version=HIERARCHY,label='Synthetic plant, the whole press, body and paint lines, painted body store, the assembly line and the end of line')
 for n,(e,label,level,parent) in enumerate(STATIONS,first):
  s['equipment'].append({'id':e,'label':label})
  h['nodes'].append({'equipmentInstanceId':e,'label':label,'equipmentLevel':level,'parentEquipmentInstanceId':parent,'evidenceRefs':[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}}]})
 for section in ('attributionRules','impactRules','sceneBindings'):
  for d in s[section]:
   d['version']=VERSIONS.get(d['id'],'1.4.0')
   if 'equipmentRef' in d:d['equipmentRef']['version']=HIERARCHY
   if 'attributionRuleRef' in d:d['attributionRuleRef']['version']=VERSIONS.get(d['attributionRuleRef']['id'],'1.4.0')
 cite={n['equipmentInstanceId']:n['evidenceRefs'][0] for n in h['nodes']}
 s['sceneBindings']+=[{**copy.deepcopy(s['sceneBindings'][-1]),'id':line,'version':'1.0.0','scopeRoot':line,
  'prims':[{'primPath':p,'equipmentInstanceId':e} for e,p in prims.items()],'evidenceRefs':[cite[e] for e in prims]} for line,prims in SCENES.items()]
 s['stationUses'][0].update(version='1.2.0',scope=[p.rpartition(':')[2] for p in SCANNED],profile=copy.deepcopy(USE))
 return s
def built(folder):return publish(state(),folder,sets=shops.SETS,id='body-equipment-fixture')
def named(folder,id):return next(folder+'/'+p.name for p in sorted((BUNDLE/folder).glob('*.json')) if base.load(p)['id']==id)
CASES=[('the press in the scene of the body line','scene-bindings','body-line',lambda d:d['prims'][0].update(equipmentInstanceId='press1'),'scene-binding.outside-scope'),
 ('the framing cell without one of its robots','scene-bindings','body-line',lambda d:d['prims'].pop(4),'scene-binding.incomplete'),
 ('both sides in one prim','scene-bindings','body-line',lambda d:d['prims'][2].update(primPath=d['prims'][1]['primPath']),'scene-binding.duplicate-prim')]
class Body(unittest.TestCase):
 def test_the_workspace_exports_the_fixture(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   _,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_the_equipment_before_is_unchanged(self):
  before,after=(base.load(b/'hierarchy/0.json')['nodes'] for b in (paint.BUNDLE,BUNDLE))
  self.assertEqual(after[:len(before)],before);self.assertEqual([(n['equipmentInstanceId'],n['label'],n['equipmentLevel'],n['parentEquipmentInstanceId']) for n in after[len(before):]],STATIONS)
 def test_rules_and_scenes_change_only_in_the_versions(self):
  def plain(d):
   d=copy.deepcopy(d);d['version']=''
   for ref in ('equipmentRef','attributionRuleRef'):
    if ref in d:d[ref]['version']=''
   return d
  for folder in ('attribution-rules','impact-rules','scene-bindings'):
   old,new=({base.load(p)['id']:base.load(p) for p in (b/folder).glob('*.json')} for b in (paint.BUNDLE,BUNDLE))
   added={i for i in SCENES if new.pop(i,None)};self.assertEqual(added,set(SCENES) if folder=='scene-bindings' else set())
   self.assertEqual({i:plain(d) for i,d in new.items()},{i:plain(d) for i,d in old.items()});self.assertTrue(all(new[i]['version']!=old[i]['version'] for i in old))
 def test_the_scenes_hold_both_lines(self):
  for line,prims in SCENES.items():
   table=base.load(BUNDLE/named('scene-bindings',line));self.assertEqual({p['equipmentInstanceId']:p['primPath'] for p in table['prims']},prims);self.assertEqual((table['scopeRoot'],table['equipmentRef']['version']),(line,HIERARCHY))
 def test_the_station_use_is_one_pinned_file(self):
  self.assertEqual([p.name for p in (BUNDLE/'data').glob('station-use-*')],['station-use-0.json'])
  art=base.load(BUNDLE/'evidence/station-use-0.json');self.assertEqual((art['id'],art['file']['mediaType'],art['version']),('station-use-line2',su.MEDIA,'1.2.0'))
  raw=(BUNDLE/'data/station-use-0.json').read_bytes();self.assertEqual(art['file']['sha256'],hashlib.sha256(raw).hexdigest());self.assertEqual(su.profile(raw),USE)
class Parity(SceneParity):
 """The same verdict from Tyr and from Bifrost's gate."""
 test_an_older_proposal_cannot_list_the_table=None
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,folder,id,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,edit(named(folder,id),mutate)),[code])
if __name__=='__main__':unittest.main()
