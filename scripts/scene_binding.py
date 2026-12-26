"""2.30 scene binding: which prim of one USD scene stands for which equipment, approved as one table.

The document id is the scene id. The table covers every equipment under scopeRoot that has a target instance, one prim each.
Tyr checks it before export with the scene-binding.* codes Bifrost's publish check uses. Whether the prims exist in the scene
is the scene checker's question: no scene is read here, and no scene digest is recorded, so moving a camera needs no approval.
"""
import re
from semantic_lifecycle import require
KIND='scene-binding'
VERSION='2.30.0'
PRIM=re.compile(r'(/[A-Za-z_][A-Za-z0-9_]*)+')

def under(parents,equipment,root):
 """The hierarchy check has already refused cycles and missing parents."""
 while equipment is not None and equipment!=root:equipment=parents[equipment]
 return equipment==root

def validate(docs):
 """docs: every document in one package."""
 docs=list(docs);scenes=set()
 for s in (d for d in docs if d.get('kind')==KIND):
  require(s['id'] not in scenes,'scene-binding.duplicate-scene');scenes.add(s['id'])
  h=next((d for d in docs if d.get('kind')=='equipment-hierarchy' and (d['id'],d['version'])==(s['equipmentRef']['id'],s['equipmentRef']['version'])),None)
  require(h is not None,'scene-binding.unresolved')
  parents={n['equipmentInstanceId']:n['parentEquipmentInstanceId'] for n in h['nodes']};root=s['scopeRoot']
  require(root in parents,'scene-binding.unresolved')
  paths=set();bound=set()
  for p in s['prims']:
   path,equipment=p['primPath'],p['equipmentInstanceId']
   require(PRIM.fullmatch(path) is not None,'scene-binding.prim-path')
   require(equipment in parents,'scene-binding.unresolved')
   require(path not in paths,'scene-binding.duplicate-prim');paths.add(path)
   require(equipment not in bound,'scene-binding.duplicate-equipment');bound.add(equipment)
   require(under(parents,equipment,root),'scene-binding.outside-scope')
  required={d['equipmentInstanceId'] for d in docs if d.get('kind')=='target-instance' and under(parents,d['equipmentInstanceId'],root)}
  require(required<=bound,'scene-binding.incomplete')
  cited={r['artifactId'] for r in s['evidenceRefs']}
  scope={e for d in docs if d.get('kind')=='evidence-artifact' and d['id'] in cited for e in d['scope']}
  require(bound<=scope,'scene-binding.evidence-scope')
