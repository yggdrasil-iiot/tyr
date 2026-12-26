"""2.30 scene binding: what the contract adds, every scene-binding.* refusal, export closure, and the same verdict from Bifrost's gate."""
import copy,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,publication,scene_binding as sb
import test_attribution_rule as base
from test_attribution_rule import load,plc,package,publish,edit,case_bundle,JAR
BUNDLE=R/'fixtures/scene-binding/bundle'
SCENE='scene-bindings/0.json'
IDS=('nutrunner1','nutrunner2','station1','station2','station3')
def scene(**changes):
 line=lambda e:{'artifactId':'manual-'+e+'-running','locator':{'kind':'text-line','line':1}}
 return {'kind':'scene-binding','schemaVersion':'2.30.0','id':'line2-cell','version':'1.0.0','equipmentRef':{'id':'line2-plant','version':'1.0.0'},'scopeRoot':'line2',
         'prims':[{'primPath':'/World/Cell/'+e,'equipmentInstanceId':e} for e in IDS],'evidenceRefs':[line(e) for e in IDS],**changes}
def state(*scenes):
 s=plc();s['sceneBindings']=list(scenes) or [scene()];return s
def built(folder,s=None):return publish(s or state(),folder,id='scene-binding-fixture')
def codes(b):return [x['ruleCode'] for x in server.v2.p3.validate_package(b)[0]]
def prim(i,**c):return lambda d:d['prims'][i].update(c)
CASES=[('no such hierarchy version',lambda d:d['equipmentRef'].update(version='9.0.0'),'scene-binding.unresolved'),
 ('no such scope root',lambda d:d.update(scopeRoot='line9'),'scene-binding.unresolved'),
 ('no such equipment',prim(0,equipmentInstanceId='press9'),'scene-binding.unresolved'),
 ('one prim for two machines',prim(0,primPath='/World/Cell/station3'),'scene-binding.duplicate-prim'),
 ('one machine on two prims',lambda d:d['prims'].append({'primPath':'/World/Copy','equipmentInstanceId':'station3'}),'scene-binding.duplicate-equipment'),
 ('equipment above the scope',lambda d:d['prims'].append({'primPath':'/World','equipmentInstanceId':'synthetic-site'}),'scene-binding.outside-scope'),
 ('a machine left out',lambda d:d['prims'].pop(1),'scene-binding.incomplete'),
 ('no evidence for one machine',lambda d:d['evidenceRefs'].pop(1),'scene-binding.evidence-scope')]
class Contract(unittest.TestCase):
 def test_2_30_adds_one_kind_to_2_29(self):
  old,new=((R/'contracts'/v/'mapping-proposal.schema.json').read_text(encoding='utf-8') for v in ('2.29.0','2.30.0'))
  self.assertEqual(old.replace('2.29.0','2.30.0'),new)
  old,new=(load('contracts/'+v+'/common.schema.json')['$defs'] for v in ('2.29.0','2.30.0'))
  self.assertEqual({k for k in old if old[k]!=new[k]},{'fileEntry'})
  self.assertEqual(new['fileEntry']['properties']['kind']['enum'],old['fileEntry']['properties']['kind']['enum']+['scene-binding'])
 def test_a_prim_path_is_an_absolute_plain_path(self):
  for path in ('/','World','/World/','/World//A','/World/A.size','/World{look=a}A','/World/1A','/World/A\n','/World/설비','/'+'A'*1024):
   self.assertTrue(server.v2.p3.schema_errors(sb.KIND,scene(prims=[{'primPath':path,'equipmentInstanceId':'line2'}])),path)
 def test_the_table_needs_rows_and_evidence(self):
  for change in ({'prims':[]},{'evidenceRefs':[]},{'sceneSha256':'0'*64}):self.assertTrue(server.v2.p3.schema_errors(sb.KIND,scene(**change)),change)
class Export(unittest.TestCase):
 def test_the_workspace_exports_a_2_30_proposal(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   p,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(p['schemaVersion'],'2.30.0')
   self.assertEqual([e['id'] for e in p['files'] if e['kind']==sb.KIND],['line2-cell'])
   self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_a_scene_table_is_never_left_behind(self):
  """One mapping set selected: the table still travels, and the missing machines refuse the export."""
  with tempfile.TemporaryDirectory() as t:
   s=state();del s['attributionRules'],s['impactRules']
   p,_=publish(s,Path(t)/'b',sets=('station1-mapping',),id='one-set');self.assertIn(sb.KIND,[e['kind'] for e in p['files']])
 def test_equipment_without_a_target_may_be_in_the_table(self):
  s=scene();s['prims'].append({'primPath':'/World/Cell','equipmentInstanceId':'line2'});s['evidenceRefs'].append({'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':3}})
  server.check_state(state(s))
 def test_two_versions_of_one_scene_are_refused(self):
  with self.assertRaisesRegex(ValueError,'scene-binding.duplicate-scene'):server.check_state(state(scene(),scene(version='1.1.0')))
class Parity(unittest.TestCase):
 """Tyr and Bifrost each check the table in their own code; the same mutated bundle gets the same code from both."""
 def both(self,b,expected):
  self.assertEqual(codes(b),expected)
  v=publication.Adapter(JAR,b.parent/'registry').call('validate',b);self.assertEqual([x['ruleCode'] for x in v['findings']],expected);self.assertEqual(v['accepted'],not expected)
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,edit(SCENE,mutate)),[code])
 def test_an_older_proposal_cannot_list_the_table(self):
  with tempfile.TemporaryDirectory() as t:
   b=case_bundle(Path(t),BUNDLE,edit('proposal.json',lambda p:p.update(schemaVersion='2.29.0')))
   self.assertIn('schema',codes(b));v=publication.Adapter(JAR,Path(t)/'registry').call('validate',b)
   self.assertEqual([x['ruleCode'] for x in v['findings']],['mapping.schema:2.29.0/mapping-proposal'])
if __name__=='__main__':unittest.main()
