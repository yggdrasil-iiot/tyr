"""The paint buffer's exit as approved equipment: four lanes and one lift under a storage zone of their own, in the hierarchy
the line already has, and a second scene table for them. The buffer has no target instance; its table is approved all the same."""
import base64,hashlib,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,scene_binding as sb
import test_attribution_rule as base
from test_attribution_rule import plc,publish,edit,case_bundle
from test_scene_binding import Parity as SceneParity
BUNDLE=R/'fixtures/scene-binding/pbs-bundle'
LANES=tuple('pbs-lane'+str(n) for n in range(1,5))
PBS=[('pbs','Painted body store','STORAGEZONE_8','synthetic-site'),*((e,'Painted body store lane '+e[-1],'STORAGEUNIT_9','pbs') for e in LANES),
     ('pbs-lift1','Painted body store lift 1','WORKUNIT_11','pbs')]
LINE2={'nutrunner1':'/World/Line2/Tools/Nutrunner1','nutrunner2':'/World/Line2/Tools/Nutrunner2','station1':'/World/Line2/Station1','station2':'/World/Line2/Station2','station3':'/World/Line2/Station3'}
EXIT={'pbs':'/Pbs/Exit',**{e:'/Pbs/Lane'+e[-1] for e in LANES},'pbs-lift1':'/Pbs/Lift1'}
HIERARCHY='1.1.0'
def state():
 """The line's workspace with the register extended by six rows. What names the hierarchy names its new version."""
 s=plc();register=s['hierarchyEvidence'][0];rows=base64.b64decode(register['bytesBase64']).decode();first=len(rows.splitlines())+1
 raw=(rows+''.join(','.join(row)+'\n' for row in PBS)).encode()
 register.update(version=HIERARCHY,label='Synthetic plant register, line 2 and painted body store',bytesBase64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest(),scope=register['scope']+[e for e,*_ in PBS])
 cite=lambda n:[{'artifactId':'hierarchy-plant-register','locator':{'kind':'text-line','line':n}}]
 h=s['equipmentHierarchies'][0];h.update(version=HIERARCHY,label='Synthetic plant, line 2 and painted body store')
 for n,(e,label,level,parent) in enumerate(PBS,first):
  s['equipment'].append({'id':e,'label':label})
  h['nodes'].append({'equipmentInstanceId':e,'label':label,'equipmentLevel':level,'parentEquipmentInstanceId':parent,'evidenceRefs':cite(n)})
 for section,ref in (('attributionRules','equipmentRef'),('impactRules','attributionRuleRef')):
  rule=s[section][0];rule['version']=HIERARCHY;rule[ref]['version']=HIERARCHY
 line={n['equipmentInstanceId']:n['evidenceRefs'][0] for n in h['nodes']}
 table=lambda id,version,root,prims:{'kind':'scene-binding','schemaVersion':'2.30.0','id':id,'version':version,'equipmentRef':{'id':h['id'],'version':HIERARCHY},'scopeRoot':root,
  'prims':[{'primPath':p,'equipmentInstanceId':e} for e,p in prims.items()],'evidenceRefs':[line[e] for e in prims]}
 s['sceneBindings']=[table('line2-cell','1.1.0','line2',LINE2),table('pbs-exit','1.0.0','pbs',EXIT)];return s
def built(folder,s=None):return publish(s or state(),folder,id='pbs-equipment-fixture')
def table(b):
 return next('scene-bindings/'+str(i)+'.json' for i in (0,1) if base.load(b/('scene-bindings/'+str(i)+'.json'))['id']=='pbs-exit')
CASES=[('a lane the hierarchy does not hold',lambda d:d['prims'][1].update(equipmentInstanceId='pbs-lane9'),'scene-binding.unresolved'),
 ('two lanes on one prim',lambda d:d['prims'][1].update(primPath=d['prims'][2]['primPath']),'scene-binding.duplicate-prim'),
 ('one lane on two prims',lambda d:d['prims'].append({'primPath':'/Pbs/Copy','equipmentInstanceId':'pbs-lane1'}),'scene-binding.duplicate-equipment'),
 ('a station in the buffer',lambda d:d['prims'][1].update(equipmentInstanceId='station1'),'scene-binding.outside-scope'),
 ('the hierarchy before the buffer',lambda d:d['equipmentRef'].update(version='1.0.0'),'scene-binding.unresolved')]
class Pbs(unittest.TestCase):
 def test_the_workspace_exports_the_fixture(self):
  server.check_state(state())
  with tempfile.TemporaryDirectory() as t:
   p,findings=built(Path(t)/'b');self.assertEqual(findings,[]);self.assertEqual(sorted(e['id'] for e in p['files'] if e['kind']==sb.KIND),['line2-cell','pbs-exit'])
   self.assertEqual(base.tree(Path(t)/'b'),base.tree(BUNDLE))
 def test_nothing_of_the_line_changes_but_what_names_the_hierarchy(self):
  before,after=(base.tree(R/'fixtures'/p) for p in ('attribution-rule/plc-stamped-bundle','scene-binding/pbs-bundle'))
  self.assertEqual({p.split('/')[0] for p in before.keys()|after.keys() if before.get(p)!=after.get(p)},
                   {'proposal.json','submission.json','hierarchy','data','evidence','attribution-rules','impact-rules','scene-bindings'})
  self.assertEqual({p for p in before if p.startswith(('data/','evidence/')) and before[p]!=after[p]},{'data/hierarchy-0.csv','evidence/hierarchy-0.json'})
class Parity(SceneParity):
 """The same verdict from Tyr and from Bifrost's gate."""
 test_an_older_proposal_cannot_list_the_table=None
 def test_the_bundle_is_accepted_by_both(self):
  with tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,lambda b:None),[])
 def test_every_refusal_agrees(self):
  for name,mutate,code in CASES:
   with self.subTest(name),tempfile.TemporaryDirectory() as t:self.both(case_bundle(Path(t),BUNDLE,edit(table(BUNDLE),mutate)),[code])
if __name__=='__main__':unittest.main()
