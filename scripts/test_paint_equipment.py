"""The whole paint line as approved equipment: pretreatment and e-coat, its oven, sealer, primer, base, clear, the paint oven and the
check. Cars are scanned where several of them stay at once and where they are checked; in a booth the skid tells which car it is."""
import base64,copy,hashlib,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,station_use as su
import test_attribution_rule as base,test_eol_equipment as eol,test_shop_equipment as shops
from test_attribution_rule import publish,edit,case_bundle
from test_scene_binding import Parity as SceneParity
BUNDLE=R/'fixtures/scene-binding/paint-bundle'
STATIONS=[('pt-ed-cell','Pretreatment and e-coat','WORKCELL_6','paint-line'),('ed-oven','E-coat oven','WORKCELL_6','paint-line'),('sealer-cell','Sealer cell','WORKCELL_6','paint-line'),
 ('primer-booth','Primer booth','WORKCELL_6','paint-line'),('clear-booth','Clear booth','WORKCELL_6','paint-line'),('paint-inspect','Paint inspection','WORKCELL_6','paint-line')]
HIERARCHY='1.5.0'
VERSIONS={'line2-attribution':HIERARCHY,'line2-impact':HIERARCHY,'line2-cell':HIERARCHY,'pbs-exit':'1.4.0','eol-line':'1.1.0'}  # what names the hierarchy gets a version of its own
PRIMS={'pt-ed-cell':'/PaintLine/Dip','ed-oven':'/PaintLine/DipOven','sealer-cell':'/PaintLine/Sealer','primer-booth':'/PaintLine/Primer','paint-booth':'/PaintLine/Booth',
 'clear-booth':'/PaintLine/Clear','paint-oven':'/PaintLine/Oven','paint-inspect':'/PaintLine/Inspect'}
PAINT='synthetic-site:paint-line:'
SCANNED=eol.SCANNED+[PAINT+s for s in ('pt-ed-cell','ed-oven','paint-oven','paint-inspect')]
USE={**eol.USE,'scannedStations':SCANNED,'capacities':[{'station':PAINT+s,'units':n} for s,n in (('pt-ed-cell',2),('ed-oven',3),('paint-oven',3))]}
def state():
 """The workspace with the end of the line, extended by six rows of the register, their scene and a new station use."""
 s=eol.state();register=s['hierarchyEvidence'][0];rows=base64.b64decode(register['bytesBase64']).decode();first=len(rows.splitlines())+1
 raw=(rows+''.join(','.join(row)+'\n' for row in STATIONS)).encode()
 register.update(version=HIERARCHY,label='Synthetic plant register, the whole paint line, four shops, the assembly line and the end of line',
  bytesBase64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest(),scope=register['scope']+[e for e,*_ in STATIONS])
 h=s['equipmentHierarchies'][0];h.update(version=HIERARCHY,label='Synthetic plant, the whole paint line, four shops, painted body store, the assembly line and the end of line')
 for n,(e,label,level,parent) in enumerate(STATIONS,first):
  s['equipment'].append({'id':e,'label':label})
  h['nodes'].append({'equipmentInstanceId':e,'label':label,'equipmentLevel':level,'parentEquipmentInstanceId':parent,'evidenceRefs':[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}}]})
 for section in ('attributionRules','impactRules','sceneBindings'):
  for d in s[section]:
   d['version']=VERSIONS.get(d['id'],'1.3.0')
   if 'equipmentRef' in d:d['equipmentRef']['version']=HIERARCHY
   if 'attributionRuleRef' in d:d['attributionRuleRef']['version']=VERSIONS.get(d['attributionRuleRef']['id'],'1.3.0')
 cite={n['equipmentInstanceId']:n['evidenceRefs'][0] for n in h['nodes']}
 s['sceneBindings'].append({**copy.deepcopy(s['sceneBindings'][-1]),'id':'paint-line','version':'1.0.0','scopeRoot':'paint-line',
  'prims':[{'primPath':p,'equipmentInstanceId':e} for e,p in PRIMS.items()],'evidenceRefs':[cite[e] for e in PRIMS]})
 s['stationUses'][0].update(version='1.1.0',scope=[p.rpartition(':')[2] for p in SCANNED],profile=copy.deepcopy(USE))
 return s
def built(folder):return publish(state(),folder,sets=shops.SETS,id='paint-equipment-fixture')
def named(folder,id):return next(folder+'/'+p.name for p in sorted((BUNDLE/folder).glob('*.json')) if base.load(p)['id']==id)
CASES=[('a booth in the scene of the end of the line','scene-bindings','eol-line',lambda d:d['prims'][0].update(equipmentInstanceId='clear-booth'),'scene-binding.outside-scope'),
 ('two booths in one prim','scene-bindings','paint-line',lambda d:d['prims'][4].update(primPath=d['prims'][5]['primPath']),'scene-binding.duplicate-prim')]
class Paint(unittest.TestCase):
 def test_the_workspace_exports_the_fixture(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   _,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_the_equipment_before_is_unchanged(self):
  before,after=(base.load(b/'hierarchy/0.json')['nodes'] for b in (eol.BUNDLE,BUNDLE))
  self.assertEqual(after[:len(before)],before);self.assertEqual([(n['equipmentInstanceId'],n['label'],n['equipmentLevel'],n['parentEquipmentInstanceId']) for n in after[len(before):]],STATIONS)
 def test_rules_and_scenes_change_only_in_the_versions(self):
  def plain(d):
   d=copy.deepcopy(d);d['version']=''
   for ref in ('equipmentRef','attributionRuleRef'):
    if ref in d:d[ref]['version']=''
   return d
  for folder in ('attribution-rules','impact-rules','scene-bindings'):
   old,new=({base.load(p)['id']:base.load(p) for p in (b/folder).glob('*.json')} for b in (eol.BUNDLE,BUNDLE))
   added=new.pop('paint-line',None);self.assertEqual(added is not None,folder=='scene-bindings')
   self.assertEqual({i:plain(d) for i,d in new.items()},{i:plain(d) for i,d in old.items()});self.assertTrue(all(new[i]['version']!=old[i]['version'] for i in old))
 def test_each_station_has_one_prim(self):
  table=base.load(BUNDLE/named('scene-bindings','paint-line'));self.assertEqual({p['equipmentInstanceId']:p['primPath'] for p in table['prims']},PRIMS);self.assertEqual((table['scopeRoot'],table['equipmentRef']['version']),('paint-line',HIERARCHY))
 def test_the_station_use_is_one_pinned_file(self):
  self.assertEqual([p.name for p in (BUNDLE/'data').glob('station-use-*')],['station-use-0.json'])
  art=base.load(BUNDLE/'evidence/station-use-0.json');self.assertEqual((art['id'],art['file']['mediaType'],art['schemaVersion']),('station-use-line2',su.MEDIA,'1.1.0'))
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
