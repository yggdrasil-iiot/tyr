"""A line from its register: what one run writes, what a second run changes, what is refused, and Bifrost's verdict."""
import csv,datetime,io,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'backend'),str(R/'scripts')]
import server,publication,line_onboarding as lo
from test_attribution_rule import JAR
FIXTURE=R/'fixtures/line-onboarding';DER=R/'fixtures/command-binding/bundle/data/server-certificate-0.der'
ONE,TWO,HELD='l3-nutrunner1','l3-nutrunner2','l3-nutrunner3'
class Line(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
  for n in ('register.csv','nutrunner.type.json'):shutil.copyfile(FIXTURE/n,self.dir/n)
  shutil.copyfile(DER,self.dir/'server.der')
  self.edit('setup.json',lambda d:d['servers'][0]['certificate'].update(path='server.der'),FIXTURE/'setup.json')
  self.store=server.Store(self.dir/'w.sqlite3')
 def edit(self,name,change,source=None):
  d=json.loads((source or self.dir/name).read_text(encoding='utf-8'));change(d);(self.dir/name).write_text(json.dumps(d),encoding='utf-8')
 def register(self,change):
  rows=list(csv.reader((self.dir/'register.csv').read_text(encoding='utf-8').splitlines()));change(rows)
  o=io.StringIO();csv.writer(o,lineterminator='\n').writerows(rows);(self.dir/'register.csv').write_text(o.getvalue(),encoding='utf-8',newline='\n')
 def cell(self,equipment,column,value):
  self.register(lambda rows:next(r for r in rows if r[0]==equipment).__setitem__(lo.COLUMNS.index(column),value))
 def add(self,n,**cells):
  row=dict(zip(lo.COLUMNS,['l3-nutrunner%d'%n,'Nutrunner %d'%n,'WORKUNIT_11','l3-station1','nutrunner@1.0.0','sim','Line3/Station1/Nutrunner%d'%n,'','']),**cells);self.register(lambda rows:rows.append(list(row.values())))
 def run_(self,**k):
  sha=lo.plan(self.store,self.dir/'setup.json',**k)[2]['planSha256'];return lo.apply(self.store,self.dir/'setup.json',sha,**k)
 def state(self):return lo.flat(lo.load(self.store)[1])
 def refused(self,*parts,**k):
  before=lo.load(self.store)
  with self.assertRaises(ValueError) as e:lo.plan(self.store,self.dir/'setup.json',**k)
  for p in parts:self.assertIn(p,str(e.exception))
  self.assertEqual(lo.load(self.store),before)
class First(Line):
 def test_one_row_is_everything_an_author_would_write(self):
  r=self.run_();self.assertEqual((r['machines'],r['new'],r['held'],r['findings']),(2,[ONE,TWO],{HELD:'the controller has no visit id yet'},[]))
  s=self.state();self.assertEqual(sum(lo.machine(k,d)==ONE for k,d in s.items()),11)  # connection, seven sources, target, mapping, command link
  self.assertEqual(s['sources/l3-nutrunner1-torque']['definition']['access']['identifier'],'Line3/Station1/Nutrunner1.Torque')
  self.assertEqual(s['sources/l3-nutrunner2-torque']['definition']['access']['identifier'],'Line3/Legacy/N2/ActualTorque')
  self.assertEqual([k for k in s if HELD in k],['equipment/'+HELD]);self.assertIn(HELD,[n['equipmentInstanceId'] for n in s['equipmentHierarchies/line3-plant']['nodes']])
  self.assertIn('Line3/Legacy/N2/ActualTorque',s['sources/l3-nutrunner2-torque']['note'])
 def test_the_same_input_writes_the_same_bytes(self):
  self.run_();other=server.Store(self.dir/'other.sqlite3');first,self.store=self.store,other;self.run_()
  for a,b in ((lo.load(first)[1],lo.load(other)[1]),):self.assertEqual(json.dumps(a),json.dumps(b))
 def test_every_bad_row_is_named_at_once(self):
  self.cell(ONE,'type','nutrunner@9.0.0');self.cell(TWO,'overrides','speed=X');self.cell(HELD,'equipmentLevel','MACHINE');self.add(4,parent='nowhere');self.add(5,nodePrefix='Line3/Station1/Nutrunner4')
  self.refused('line 5: l3-nutrunner1: type nutrunner@9.0.0',"line 6: l3-nutrunner2: override 'speed=X'","line 7: l3-nutrunner3: equipmentLevel 'MACHINE'",'line 8: parent nowhere','line 9: l3-nutrunner5 torque reads the node of l3-nutrunner4 torque on line 8')
 def test_the_setup_must_supply_what_a_method_needs(self):
  self.edit('setup.json',lambda d:(d.update(command=None),d['servers'][0].update(certificate=None)));self.refused('names no command edge','has no certificate')
 def test_a_type_whose_signals_and_members_differ_is_refused(self):
  self.edit('nutrunner.type.json',lambda d:d['signals'].pop());self.refused('signals and semantic members differ')
 def test_a_method_link_names_the_signals_a_call_changes(self):
  r=self.run_();link=self.state()['commandBindings/'+ONE+'-work-order'];self.assertEqual(r['changesUndeclared'],[])
  self.assertEqual((link['schemaVersion'],link['effects']),('2.32.0',{'mappingSetRef':link['visit']['mappingSetRef'],'mappingIds':[ONE+'-selected-process',ONE+'-selection-count']}))
  self.assertEqual(self.state()['sources/'+ONE+'-selection-count']['definition']['access']['identifier'],'Line3/Station1/Nutrunner1/JoiningProcessManagement.SelectionCount')
 def test_a_type_that_does_not_say_is_written_as_before_and_named(self):
  self.edit('nutrunner.type.json',lambda d:d['workOrderMethod'].pop('changedSignals'));r=self.run_();link=self.state()['commandBindings/'+ONE+'-work-order']
  self.assertEqual((link['schemaVersion'],'effects' in link,r['changesUndeclared'],r['findings']),('2.31.0',False,['nutrunner@1.0.0'],[]))
 def test_a_changed_signal_is_one_of_the_type_and_not_the_visit(self):
  self.edit('nutrunner.type.json',lambda d:d['workOrderMethod'].update(changedSignals=['speed','visit','running']))
  self.refused('changedSignals names speed, which the type does not have','changedSignals names visit, which decides whether the Method may run')
  for bad in ([],['running','running']):self.edit('nutrunner.type.json',lambda d:d['workOrderMethod'].update(changedSignals=bad));self.refused('changedSignals')
 def test_a_signal_may_have_its_own_age_and_the_others_keep_the_type_s(self):
  self.run_();ages={m['mappingId']:m['temporalPolicy']['maxAgeMs'] for m in self.state()['mappings/'+ONE+'-mapping']['mappings']}
  self.assertEqual({k for k,v in ages.items() if v==86400000},{ONE+'-selected-process',ONE+'-selection-count'});self.assertEqual(set(ages.values()),{5000,86400000})
  self.edit('nutrunner.type.json',lambda d:d['signals'][0].update(maxAgeMs=86400001));self.refused('maxAgeMs')
 def test_a_plan_is_checked_as_a_save_is(self):
  self.edit('nutrunner.type.json',lambda d:d['signals'][0].update(unit={'status':'known','code':'furlong'}));self.refused('source-definition')
 def test_a_line_beyond_the_workspace_is_refused_with_the_numbers(self):
  for n in range(4,204):self.add(n)
  self.refused('split it','sources 1414 of 1000')
 def test_a_stale_plan_is_refused(self):
  sha=lo.plan(self.store,self.dir/'setup.json')[2]['planSha256'];self.add(4)
  with self.assertRaisesRegex(ValueError,'plan again'):lo.apply(self.store,self.dir/'setup.json',sha)
class Again(Line):
 def setUp(self):super().setUp();self.run_();self.before=self.state();self.revision=lo.load(self.store)[0]
 def changed(self):
  after=self.state();return {k for k in after.keys()|self.before.keys() if after.get(k)!=self.before.get(k)}
 def version(self,key):
  d=self.state()[key];return d.get('definition',d)['version']
 def test_nothing_changed_saves_nothing(self):
  self.assertFalse(self.run_()['saved']);self.assertEqual(lo.load(self.store)[0],self.revision)
 def test_a_new_export_date_alone_changes_nothing(self):
  self.edit('setup.json',lambda d:d['register'].update(capturedAt='2027-01-05T00:00:00Z'));self.assertFalse(self.run_()['saved'])
 def test_added_equipment_leaves_the_others_signals_alone(self):
  self.add(4);r=self.run_();self.assertEqual((r['new'],r['changed'],r['references']),(['l3-nutrunner4'],[],[ONE,TWO]))
  self.assertEqual({k for k in self.changed() if ONE in k},{'commandBindings/'+ONE+'-work-order'})  # it names the hierarchy and the certificate by version
 def test_a_new_address_moves_that_signal_and_what_names_it(self):
  self.cell(ONE,'overrides','torque=Line3/New/Torque');r=self.run_();self.assertEqual((r['changed'],r['references']),([ONE],[]))
  self.assertEqual([self.version(k) for k in ('sources/l3-nutrunner1-torque','sources/l3-nutrunner1-running','mappings/l3-nutrunner1-mapping','targets/l3-nutrunner1')],['1.1.0','1.0.0','1.1.0','1.0.0'])
 def test_a_type_changes_only_under_a_new_version_and_only_where_the_register_says(self):
  self.edit('nutrunner.type.json',lambda d:d['temporalPolicy'].update(maxAgeMs=2000));self.refused('type nutrunner@1.0.0 changed without a new version')
  shutil.copyfile(self.dir/'nutrunner.type.json',self.dir/'v2.json');shutil.copyfile(FIXTURE/'nutrunner.type.json',self.dir/'nutrunner.type.json')
  self.edit('v2.json',lambda d:d.update(version='1.1.0'));self.edit('setup.json',lambda d:d['types'].append('v2.json'));self.cell(ONE,'type','nutrunner@1.1.0')
  self.assertEqual(self.run_()['changed'],[ONE]);s=self.state();self.assertEqual([s['mappings/'+i+'-mapping']['mappings'][0]['temporalPolicy']['maxAgeMs'] for i in (ONE,TWO)],[2000,5000])
 def test_a_site_that_starts_to_declare_changes_does_it_under_a_new_type_version(self):
  self.edit('nutrunner.type.json',lambda d:d['workOrderMethod'].update(changedSignals=['selection-count']));self.refused('type nutrunner@1.0.0 changed without a new version')
  shutil.copyfile(self.dir/'nutrunner.type.json',self.dir/'v2.json');shutil.copyfile(FIXTURE/'nutrunner.type.json',self.dir/'nutrunner.type.json')
  self.edit('v2.json',lambda d:d.update(version='1.1.0'));self.edit('setup.json',lambda d:d['types'].append('v2.json'));self.cell(ONE,'type','nutrunner@1.1.0')
  self.assertEqual(self.run_()['changed'],[ONE]);s=self.state();self.assertEqual(self.version('commandBindings/'+ONE+'-work-order'),'1.1.0')
  self.assertEqual([s['commandBindings/'+i+'-work-order']['effects']['mappingIds'] for i in (ONE,TWO)],[[ONE+'-selection-count'],[TWO+'-selected-process',TWO+'-selection-count']])
 def test_a_replaced_certificate_reaches_every_link_and_no_signal(self):
  key=ec.generate_private_key(ec.SECP256R1());name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'replaced')]);day=datetime.datetime(2026,12,1)
  uri=self.before['commandBindings/'+ONE+'-work-order']['endpointRef']['applicationUri']
  c=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(7).not_valid_before(day).not_valid_after(day.replace(year=2030)).add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(uri)]),False).sign(key,hashes.SHA256())
  (self.dir/'server.der').write_bytes(c.public_bytes(serialization.Encoding.DER));r=self.run_()
  self.assertEqual(self.changed(),{'serverCertificates/sim','commandBindings/'+ONE+'-work-order','commandBindings/'+TWO+'-work-order'});self.assertEqual(r['changed'],[ONE,TWO])
  self.assertEqual(self.state()['commandBindings/'+ONE+'-work-order']['endpointRef']['certificates'][0]['certificateRef']['version'],'1.1.0')
 def test_equipment_leaves_only_on_request_and_returns_under_a_new_version(self):
  gone=[];self.register(lambda rows:gone.append(rows.pop(4)));self.refused('no longer generated: '+ONE,'--remove');self.assertEqual(self.run_(remove=True)['removed'],[ONE])
  self.assertFalse([k for k in self.state() if ONE in k]);self.register(lambda rows:rows.append(gone[0]));self.assertEqual(self.run_()['new'],[ONE]);self.assertEqual(self.version('sources/l3-nutrunner1-torque'),'1.1.0')
 def test_a_hold_takes_equipment_out_only_on_request(self):
  self.cell(ONE,'hold','being rebuilt');self.refused(ONE);self.assertEqual(self.run_(remove=True)['removed'],[ONE]);self.assertIn('equipment/'+ONE,self.state())
 def test_a_document_edited_by_hand_is_not_overwritten(self):
  rev,w,_=lo.load(self.store);next(d for d in w['targets'] if d['id']==ONE)['label']='Renamed in the editor';self.store.save(rev,w);self.cell(TWO,'label','N2');self.refused('targets/'+ONE+': edited by hand')
 def test_what_an_author_added_stays(self):
  rev,w,_=lo.load(self.store);w['equipment'].append({'id':'bench','label':'Bench'});self.store.save(rev,w);self.add(4);self.run_();self.assertIn('equipment/bench',self.state())
class Weld(Line):
 """A weld controller: its units came with contract 2.33.0, and only the documents that use them take that version."""
 def setUp(self):
  super().setUp();shutil.copyfile(FIXTURE/'weld-controller.type.json',self.dir/'weld-controller.type.json')
  self.edit('setup.json',lambda d:d['types'].append('weld-controller.type.json'));self.add(4,equipmentInstanceId='l3-weld1',label='Weld 1',type='weld-controller@1.0.0',nodePrefix='Line3/Station1/Weld1')
 def test_only_what_uses_the_units_takes_the_new_version(self):
  self.run_();s=self.state()
  self.assertEqual({k:s['sources/l3-weld1-'+k]['definition']['unit']['code'] for k in ('weld-current','weld-time','electrode-force')},{'weld-current':'kA','weld-time':'ms','electrode-force':'kN'})
  self.assertEqual({k for k,d in s.items() if (d.get('definition') or d).get('schemaVersion')=='2.33.0'},{'semantics/weld-controller-model','mappings/l3-weld1-mapping',*('sources/l3-weld1-'+k for k in ('weld-current','weld-time','electrode-force'))})
 def test_an_older_model_has_no_such_unit(self):
  self.edit('weld-controller.type.json',lambda d:d['semanticDefinition'].update(schemaVersion='2.12.0'));self.refused('semantic-definition')
 def test_a_unit_outside_the_list_is_refused(self):
  self.edit('weld-controller.type.json',lambda d:(d['signals'][0]['unit'].update(code='A'),d['semanticDefinition']['members'][0]['unit'].update(code='A')));self.refused('source-definition',"'code': 'A'")
 def test_the_older_proposal_cannot_carry_it(self):
  self.run_();r=lo.submit(self.store,'line3-1','proposer',publication.Adapter());self.assertEqual(r['preflightFindings'],[]);p=Path(r['path'])/'proposal.json'
  d=json.loads(p.read_text(encoding='utf-8'));self.assertEqual(d['schemaVersion'],'2.33.0');d['schemaVersion']='2.32.0';server.contracts.save(p,d)
  self.assertIn({'ruleCode':'unit.envelope','path':'proposal.json'},server.v2.p3.validate_package(p.parent)[0])
 def test_bifrost_accepts_the_submission(self):
  self.run_();r=lo.submit(self.store,'line3-1','proposer',publication.Adapter())
  p=subprocess.run(['java','-jar',str(JAR),'mapping','validate',r['path']],capture_output=True,text=True);self.assertTrue(json.loads(p.stdout)['accepted'],p.stdout)
class States(Line):
 """A station whose definition says what its state codes mean, contract 2.34.0. The same mistakes are refused here and by Bifrost."""
 TYPE='transfer-station.type.json'
 def setUp(self):
  super().setUp();shutil.copyfile(FIXTURE/self.TYPE,self.dir/self.TYPE)
  self.edit('setup.json',lambda d:d['types'].append(self.TYPE));self.add(4,equipmentInstanceId='l3-transfer1',label='Transfer 1',type='transfer-station@1.0.0',nodePrefix='Line3/Station1/Transfer1')
 def submitted(self,change=None):
  """The rule codes of a submission, from Tyr and from Bifrost, after a change to its documents."""
  self.run_();r=lo.submit(self.store,'line3-1','proposer',publication.Adapter());root=Path(r['path'])
  if change:
   p=root/'proposal.json';d=json.loads(p.read_text(encoding='utf-8'));change(d,root)
   for e in d['files']:e['sha256']=server.contracts.hashed(root/e['path'])
   server.contracts.save(p,d);s=json.loads((root/'submission.json').read_text(encoding='utf-8'));s['proposalSha256']=s['workspaceSha256']=server.contracts.hashed(p);server.contracts.save(root/'submission.json',s)
  b=json.loads(subprocess.run(['java','-jar',str(JAR),'mapping','validate',str(root)],capture_output=True,text=True).stdout)
  return sorted(e['ruleCode'] for e in server.v2.p3.validate_package(root)[0]),sorted(f['ruleCode'] for f in b['findings'])
 @staticmethod
 def document(kind,id,mutation):
  def change(proposal,root):
   p=root/next(e['path'] for e in proposal['files'] if (e['kind'],e['id'])==(kind,id));d=json.loads(p.read_text(encoding='utf-8'));mutation(d);server.contracts.save(p,d)
  return change
 def both(self,code,change):self.assertEqual(self.submitted(change),([code],[code]))
 def model(self,mutation):return self.document('semantic-definition','transfer-station-model',lambda d:mutation(d['members'][0]))
 def test_only_the_definition_takes_the_new_version(self):
  self.assertEqual(self.submitted(),([],[]));self.assertEqual([k for k,d in self.state().items() if (d.get('definition') or d).get('schemaVersion')=='2.34.0'],['semantics/transfer-station-model'])
 def test_a_code_without_a_meaning(self):
  self.both('state.value-undeclared',self.document('mapping-set','l3-transfer1-mapping',lambda d:d['mappings'][0]['transform'][0]['entries'].append({'raw':'30','value':'BREAK'})))
 def test_one_value_has_one_meaning(self):
  self.both('state.value-duplicate',self.model(lambda m:m['states']['entries'].append({'value':'RUN','state':'NotExecuting'})))
 def test_the_text_of_the_equipment_may_be_anything(self):
  def raw(proposal,root):
   self.document('source-definition','l3-transfer1-state',lambda d:(d.update(schemaVersion='2.27.0'),d['rawRepresentation'].update(valueType='String')))(proposal,root)
   self.document('mapping-set','l3-transfer1-mapping',lambda d:d['mappings'][0].update(transform=[]))(proposal,root)
  self.both('state.values-open',raw)
 def test_only_a_status_has_states(self):self.both('state.member',self.model(lambda m:m.update(role='measurement')))
 def test_an_older_proposal_cannot_carry_it(self):self.both('state.envelope',lambda d,root:d.update(schemaVersion='2.33.0'))
 def test_a_state_outside_the_standard(self):
  self.edit(self.TYPE,lambda d:d['semanticDefinition']['members'][0]['states']['entries'][1].update(state='Starved'));self.refused('semantic-definition','Starved')
class Submitted(Line):
 def test_bifrost_accepts_the_submission(self):
  self.run_();r=lo.submit(self.store,'line3-1','proposer',publication.Adapter());self.assertEqual(r['preflightFindings'],[]);self.assertEqual(json.loads((Path(r['path'])/'proposal.json').read_text(encoding='utf-8'))['schemaVersion'],'2.32.0')
  p=subprocess.run(['java','-jar',str(JAR),'mapping','validate',r['path']],capture_output=True,text=True);self.assertTrue(json.loads(p.stdout)['accepted'],p.stdout)
if __name__=='__main__':unittest.main()
