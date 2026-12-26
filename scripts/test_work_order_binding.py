"""2.31 command binding: a Method that may be called only for a work order. What the contract changes, every refusal, export
closure, the editor keeping such a link as it is, and the same verdict from Bifrost's gate."""
import copy,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,publication,command_binding as cb,scene_binding as sb
import test_attribution_rule as base
from test_attribution_rule import load,plc,publish,edit,case_bundle,JAR
from test_scene_binding import scene
BUNDLE=R/'fixtures/work-order-binding/bundle'
CERTIFICATE='data/server-certificate-0.der'
LINK='command-bindings/0.json'
TOOL='nsu=urn:bifrost:opcua:sim;s=Line2/Station1/Nutrunner1/JoiningProcessManagement'
def sim():return load('fixtures/command-binding/workspace.json')
def link(**changes):
 return {'kind':'command-binding','schemaVersion':'2.31.0','id':'nutrunner1-select','version':'1.0.0','equipmentRef':{'id':'line2-plant','version':'1.0.0','equipmentInstanceId':'nutrunner1'},
         'command':{'group':'Bifrost:Line2','edge':'joining-edge-cmd'},'method':{'objectNodeId':TOOL,'methodNodeId':TOOL+'.SelectJoiningProcess','callForm':'opc-40450-1-select-joining-process'},
         'endpointRef':sim()['commandBindings'][0]['endpointRef'],'workOrder':{'issuer':'urn:sindri:line2'},
         'visit':{'mappingSetRef':{'id':'nutrunner1-mapping','version':'1.0.0'},'unitMappingId':'nutrunner1-unit','visitMappingId':'nutrunner1-visit','presentMappingId':'nutrunner1-present'},
         'maxValiditySeconds':30,'evidenceRefs':[{'artifactId':'manual-nutrunner1-unit','locator':{'kind':'text-line','line':1}}],**changes}
def state(*links):
 s=plc();s['serverCertificates']=[dict(sim()['serverCertificates'][0],label='Line 2 OPC UA server',scope=['nutrunner1'])];s['commandBindings']=list(links) or [link()];return s
def whole(folder):
 """The committed bundle plus its server certificate, which is the one the command-binding fixture already holds."""
 b=shutil.copytree(BUNDLE,folder/'whole');shutil.copyfile(R/'fixtures/command-binding/bundle'/CERTIFICATE,b/CERTIFICATE);return b
def built(folder,s=None,**k):return publish(s or state(),folder,**{'id':'work-order-binding-fixture',**k})
def codes(b):return [x['ruleCode'] for x in server.v2.p3.validate_package(b)[0]]
def at(key,**c):return lambda d:d[key].update(c)
CASES=[('no such equipment',at('equipmentRef',equipmentInstanceId='press9'),'command-binding.unresolved'),
 ('no such hierarchy version',at('equipmentRef',version='9.0.0'),'command-binding.unresolved'),
 ('no such mapping set',lambda d:d['visit']['mappingSetRef'].update(version='9.0.0'),'command-binding.unresolved'),
 ('no such mapping',at('visit',presentMappingId='nutrunner1-absent'),'command-binding.unresolved'),
 ("the station's visit",lambda d:d.update(visit={'mappingSetRef':{'id':'station1-mapping','version':'1.0.0'},'unitMappingId':'station1-unit','visitMappingId':'station1-visit','presentMappingId':'station1-present'}),'command-binding.visit'),
 ('one node twice',at('visit',visitMappingId='nutrunner1-unit'),'command-binding.visit'),
 ('a number as the unit',at('visit',unitMappingId='nutrunner1-torque'),'command-binding.visit'),
 ('a string as presence',at('visit',unitMappingId='nutrunner1-present',presentMappingId='nutrunner1-unit'),'command-binding.visit'),
 ('another certificate',lambda d:d['endpointRef']['certificates'][0].update(thumbprintSha1='0'*40),'command-binding.endpoint')]
class Contract(unittest.TestCase):
 def test_2_31_changes_one_kind(self):
  for name in ('mapping-proposal','common'):
   old,new=((R/'contracts'/v/(name+'.schema.json')).read_text(encoding='utf-8') for v in ('2.30.0','2.31.0'));self.assertEqual(old.replace('2.30.0','2.31.0'),new)
  old,new=(load('contracts/'+v+'/command-binding.schema.json')['properties'] for v in ('2.26.0','2.31.0'))
  self.assertEqual(set(old)-set(new),{'readBindingRef'});self.assertEqual(set(new)-set(old),{'workOrder','visit','maxValiditySeconds'})
  self.assertEqual({k for k in set(old)&set(new) if old[k]!=new[k]},{'schemaVersion','method'})
 def test_every_field_is_required(self):
  self.assertEqual(server.v2.p3.schema_errors(cb.KIND,link()),[])
  for k in set(link())-{'schemaVersion'}:
   d=link();del d[k];self.assertTrue(server.v2.p3.schema_errors(cb.KIND,d),k)
 def test_what_the_schema_refuses(self):
  for change in ({'maxValiditySeconds':0},{'maxValiditySeconds':901},{'workOrder':{'issuer':''}},{'readBindingRef':{'id':'read-binding-a','version':'1.0.0'}},{'method':dict(link()['method'],inputs=[])},{'method':dict(link()['method'],callForm='other')}):
   self.assertTrue(server.v2.p3.schema_errors(cb.KIND,link(**change)),change)
class Export(unittest.TestCase):
 def test_the_workspace_exports_a_2_31_proposal(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   p,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(p['schemaVersion'],'2.31.0');self.assertEqual(base.tree(Path(t)/'b'),base.tree(whole(Path(t))))
 def test_a_scene_table_rides_along(self):
  with tempfile.TemporaryDirectory() as t:
   p,findings=built(Path(t)/'b',dict(state(),sceneBindings=[scene()]));self.assertEqual((findings,p['schemaVersion']),([],'2.31.0'));self.assertIn(sb.KIND,[e['kind'] for e in p['files']])
 def test_the_link_travels_with_the_mappings_its_visit_is_read_from(self):
  with tempfile.TemporaryDirectory() as t:
   s=state();del s['attributionRules'],s['impactRules']
   for sets,expected in ((('nutrunner1-mapping',),True),(('station1-mapping',),False)):
    p,findings=built(Path(t)/sets[0],s,sets=sets);ids=[e['id'] for e in p['files']]
    self.assertEqual(findings,[]);self.assertEqual(('nutrunner1-select' in ids,'server-certificate-sim' in ids),(expected,expected))
 def test_a_second_link_to_the_method_is_refused(self):
  with self.assertRaisesRegex(ValueError,'command-binding.duplicate'):server.check_state(state(link(),link(id='second')))
class Editor(unittest.TestCase):
 @unittest.skipUnless(shutil.which('node'),'node is not installed')
 def test_the_form_shows_the_link_and_saves_it_unchanged(self):
  """Runs the page's own functions: the link that needs a work order comes back as it was, the older one through its fields."""
  old=sim()['commandBindings'][0]
  js='''const out={},values={};const $=id=>out[id]??={innerHTML:'',checked:true};globalThis.document={querySelectorAll:()=>[],addEventListener(){}};var render=()=>{},dirty=false;
const esc=s=>String(s),field=(id,label,v)=>{values[id]=v;return ''},select=(id,label,o,v)=>{values[id]=v;return ''},val=id=>String(values[id]??'');
'''+(R/'frontend/command-binding.js').read_text(encoding='utf-8')+'''
cbData={hierarchy:{id:'h',version:'1.0.0',equipment:[]},units:[],citable:[],profiles:[]};cbLinks='''+json.dumps([link(),old])+''';cbLinkTable();
console.log(JSON.stringify({html:out['cb-links'].innerHTML,read:cbReadLinks()}));'''
  r=subprocess.run(['node','-'],input=js,capture_output=True,text=True,encoding='utf-8');self.assertEqual(r.returncode,0,r.stderr)
  got=json.loads(r.stdout);self.assertEqual(got['read'][0],link());self.assertEqual((got['read'][1]['schemaVersion'],got['read'][1]['id']),('2.26.0',old['id']))
  for shown in (link()['method']['methodNodeId'],'urn:sindri:line2','30초'):self.assertIn(shown,got['html'])
class Parity(unittest.TestCase):
 """Tyr and Bifrost each check the link in their own code; the same mutated bundle gets the same code from both."""
 def both(self,b,expected):
  self.assertEqual(codes(b),expected)
  v=publication.Adapter(JAR,b.parent/'registry').call('validate',b);self.assertEqual([x['ruleCode'] for x in v['findings']],expected);self.assertEqual(v['accepted'],not expected)
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),whole(Path(t)),lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),whole(Path(t)),edit(LINK,mutate)),[code])
 def test_a_second_link_agrees(self):
  def second(b):
   d=load(b/LINK);d['id']='second';server.contracts.save(b/'command-bindings/second.json',d)
   p=load(b/'proposal.json');p['files'].append({'path':'command-bindings/second.json','kind':d['kind'],'id':'second','version':d['version'],'sha256':''});server.contracts.save(b/'proposal.json',p)
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),whole(Path(t)),second),['command-binding.duplicate'])
 def test_an_older_proposal_cannot_carry_the_link(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),whole(Path(t)),edit('proposal.json',lambda p:p.update(schemaVersion='2.30.0'))),['command-binding.envelope'])
if __name__=='__main__':unittest.main()
