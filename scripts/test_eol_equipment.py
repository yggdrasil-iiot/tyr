"""The end of the line as approved equipment: wheel alignment, roll test, final check and rework, in a line of its own. The bundle
also holds the station use, which tells the execution system that cars are scanned there as on the assembly line."""
import base64,copy,hashlib,json,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,binding_profiles as bp,station_use as su
import test_attribution_rule as base,test_assembly_equipment as assembly,test_shop_equipment as shops
from test_attribution_rule import publish,edit,case_bundle
from test_scene_binding import Parity as SceneParity
BUNDLE=R/'fixtures/scene-binding/eol-bundle'
STATIONS=[('eol-line','End of line','PRODUCTIONLINE_5','synthetic-site'),('eol-align','Wheel alignment','WORKCELL_6','eol-line'),('eol-roll','Roll test','WORKCELL_6','eol-line'),
 ('eol-final','Final check','WORKCELL_6','eol-line'),('eol-rework','Rework','WORKCELL_6','eol-line')]
HIERARCHY='1.4.0'
VERSIONS={'line2-attribution':HIERARCHY,'line2-impact':HIERARCHY,'line2-cell':HIERARCHY,'pbs-exit':'1.3.0'}  # what names the hierarchy gets a version of its own
PRIMS={'eol-align':'/EndOfLine/Align','eol-roll':'/EndOfLine/Roll','eol-final':'/EndOfLine/Final','eol-rework':'/EndOfLine/Rework'}
LINE='synthetic-site:line2:'
TOOLS=[LINE+'station'+n for n in '123']
SCANNED=[LINE+'trim-doors-off',*TOOLS,*(LINE+s for s in ('glass-cell','marriage','wheel-station','fluid-fill','doors-on')),*('synthetic-site:eol-line:'+e for e,*_ in STATIONS[1:])]
USE={'profileVersion':'0.1.0','scannedStations':SCANNED,'toolStations':TOOLS,'capacities':[]}
def state():
 """The workspace with the whole assembly line, extended by five rows of the register and the station use."""
 s=assembly.state();register=s['hierarchyEvidence'][0];rows=base64.b64decode(register['bytesBase64']).decode();first=len(rows.splitlines())+1
 raw=(rows+''.join(','.join(row)+'\n' for row in STATIONS)).encode()
 register.update(version=HIERARCHY,label='Synthetic plant register, four shops, the assembly line and the end of line',bytesBase64=base64.b64encode(raw).decode(),
  sha256=hashlib.sha256(raw).hexdigest(),scope=register['scope']+[e for e,*_ in STATIONS])
 h=s['equipmentHierarchies'][0];h.update(version=HIERARCHY,label='Synthetic plant, four shops, painted body store, the assembly line and the end of line')
 for n,(e,label,level,parent) in enumerate(STATIONS,first):
  s['equipment'].append({'id':e,'label':label})
  h['nodes'].append({'equipmentInstanceId':e,'label':label,'equipmentLevel':level,'parentEquipmentInstanceId':parent,'evidenceRefs':[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}}]})
 for section in ('attributionRules','impactRules','sceneBindings'):
  for d in s[section]:
   d['version']=VERSIONS.get(d['id'],'1.2.0')
   if 'equipmentRef' in d:d['equipmentRef']['version']=HIERARCHY
   if 'attributionRuleRef' in d:d['attributionRuleRef']['version']=VERSIONS.get(d['attributionRuleRef']['id'],'1.2.0')
 cite=[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}} for n,(e,*_) in enumerate(STATIONS,first) if e in PRIMS]
 s['sceneBindings'].append({**copy.deepcopy(s['sceneBindings'][-1]),'id':'eol-line','version':'1.0.0','scopeRoot':'eol-line','prims':[{'primPath':p,'equipmentInstanceId':e} for e,p in PRIMS.items()],'evidenceRefs':cite})
 s['stationUses']=[{**{k:copy.deepcopy(s['occupancyBindings'][0][k]) for k in ('id','origin','capturedAt','reviewer','product')},'version':'1.0.0','label':'Station use of the plant',
  'scope':[p.rpartition(':')[2] for p in SCANNED],'profile':copy.deepcopy(USE)}]
 return s
def built(folder):return publish(state(),folder,sets=shops.SETS,id='eol-equipment-fixture')
def named(folder,id):return next(folder+'/'+p.name for p in sorted((BUNDLE/folder).glob('*.json')) if base.load(p)['id']==id)
CASES=[('a station of the end of line in the scene of line 2','scene-bindings','line2-cell',lambda d:d['prims'][0].update(equipmentInstanceId='eol-align'),'scene-binding.outside-scope'),
 ('two stations of the end of line in one prim','scene-bindings','eol-line',lambda d:d['prims'][1].update(primPath=d['prims'][0]['primPath']),'scene-binding.duplicate-prim'),
 ('a station the hierarchy does not hold','attribution-rules','line2-attribution',lambda d:d['stations'].append('synthetic-site:eol-line:eol-water'),'attribution.station-unresolved')]
class Eol(unittest.TestCase):
 def test_the_workspace_exports_the_fixture(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   _,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_the_equipment_before_is_unchanged(self):
  before,after=(base.load(b/'hierarchy/0.json')['nodes'] for b in (assembly.BUNDLE,BUNDLE))
  self.assertEqual(after[:len(before)],before);self.assertEqual([(n['equipmentInstanceId'],n['label'],n['equipmentLevel'],n['parentEquipmentInstanceId']) for n in after[len(before):]],STATIONS)
 def test_rules_and_scenes_change_only_in_the_versions(self):
  def plain(d):
   d=copy.deepcopy(d);d['version']=''
   for ref in ('equipmentRef','attributionRuleRef'):
    if ref in d:d[ref]['version']=''
   return d
  for folder in ('attribution-rules','impact-rules','scene-bindings'):
   old,new=({base.load(p)['id']:base.load(p) for p in (b/folder).glob('*.json')} for b in (assembly.BUNDLE,BUNDLE))
   added=new.pop('eol-line',None);self.assertEqual(added is not None,folder=='scene-bindings')
   self.assertEqual({i:plain(d) for i,d in new.items()},{i:plain(d) for i,d in old.items()});self.assertTrue(all(new[i]['version']!=old[i]['version'] for i in old))
 def test_each_station_has_one_prim(self):
  table=base.load(BUNDLE/named('scene-bindings','eol-line'));self.assertEqual({p['equipmentInstanceId']:p['primPath'] for p in table['prims']},PRIMS);self.assertEqual((table['scopeRoot'],table['equipmentRef']['version']),('eol-line',HIERARCHY))
 def test_the_station_use_is_one_pinned_file(self):
  self.assertEqual([p.name for p in (BUNDLE/'data').glob('station-use-*')],['station-use-0.json'])
  art=base.load(BUNDLE/'evidence/station-use-0.json');self.assertEqual((art['id'],art['file']['mediaType'],art['schemaVersion']),('station-use-line2',su.MEDIA,'1.1.0'))
  raw=(BUNDLE/'data/station-use-0.json').read_bytes();self.assertEqual(art['file']['sha256'],hashlib.sha256(raw).hexdigest());self.assertEqual(su.profile(raw),USE)
class StationUse(unittest.TestCase):
 def refused(self,code,change):
  s=state();change(s);self.assertRaisesRegex(ValueError,'^'+code+'$',server.check_state,s)
 def test_it_travels_with_any_choice_of_mapping_sets(self):
  with tempfile.TemporaryDirectory() as t:
   p,_=publish(state(),Path(t)/'b',sets=('station1-mapping',),id='one-set');self.assertIn('station-use-line2',[e['id'] for e in p['files']])
 def test_every_refusal(self):
  use=lambda f:lambda s:f(s['stationUses'][0]['profile'])
  for name,change in (('another version',lambda b:b.update(profileVersion='0.2.0')),('a field more',lambda b:b.update(note='x')),('no scanned station',lambda b:b.update(scannedStations=[],toolStations=[])),
   ('a station twice',lambda b:b['scannedStations'].append(TOOLS[0])),('a tool where no car is scanned',lambda b:b['toolStations'].append('synthetic-site:body-line:weld-cell')),
   ('a capacity of one',lambda b:b['capacities'].append({'station':TOOLS[0],'units':1})),('a capacity that is a truth value',lambda b:b['capacities'].append({'station':TOOLS[0],'units':True})),
   ('a capacity where no car is scanned',lambda b:b['capacities'].append({'station':'synthetic-site:paint-line:paint-oven','units':4})),
   ('two capacities of one station',lambda b:b['capacities'].extend([{'station':TOOLS[0],'units':2}]*2)),('tools that are no list',lambda b:b.update(toolStations=None))):
   with self.subTest(name):self.refused('station-use.profile',use(change))
  for name,station in (('unknown','synthetic-site:eol-line:eol-water'),('a line','synthetic-site:eol-line'),('a machine','synthetic-site:line2:station1:nutrunner1')):
   with self.subTest(name):self.refused('station-use.station',use(lambda b:b['scannedStations'].append(station)))
  self.refused('station-use.limit',lambda s:s['stationUses'].append(dict(s['stationUses'][0],id='other')));self.refused('station-use.schema',lambda s:s['stationUses'][0].pop('reviewer'))
  self.refused('station-use.scope',lambda s:s['stationUses'][0]['scope'].append('eol-water'))
 def test_duplicate_keys_and_broken_bytes(self):
  for raw in (json.dumps(USE).replace('"toolStations"','"scannedStations"').encode(),b'{',b'[]',b'\xff'):
   with self.subTest(raw[:20]):self.assertRaisesRegex(ValueError,'station-use.profile',su.profile,raw)
 def test_a_changed_use_needs_a_new_version(self):
  before,after=state(),state();after['stationUses'][0]['profile']['toolStations'].pop()
  self.assertRaisesRegex(ValueError,'station-use.version-required',bp.transition,before,after);after['stationUses'][0]['version']='1.1.0';bp.transition(before,after)
class Parity(SceneParity):
 """The same verdict from Tyr and from Bifrost's gate."""
 test_an_older_proposal_cannot_list_the_table=None
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,folder,id,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,edit(named(folder,id),mutate)),[code])
if __name__=='__main__':unittest.main()
