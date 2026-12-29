"""Station use 0.1.0: the data file of an evidence-artifact that tells the execution system how the stations are used. Cars are
scanned at the scanned stations, the tools of the tool stations take work orders, and a capacity is how many cars a station holds
at once if more than one. Stations are hierarchy paths, as in the occupancy and incident bindings. Bifrost pins and signs the bytes
and does not read them; Tyr checks them against the hierarchy here, and Sindri checks them again when it starts."""
import json
import validate_contracts as vc
import attribution_rule as ar
PREFIX='station-use-'
MEDIA='application/vnd.sindri.station-use+json'
CODE='station-use.profile'
FIELDS={'profileVersion','scannedStations','toolStations','capacities'}
def require(ok,code):
 if not ok:raise ValueError(code)
def profile(raw,code=CODE):
 """The file from its bytes: exactly the four fields, distinct stations, tools and capacities only where cars are scanned."""
 try:b=json.loads(raw,object_pairs_hook=vc.pairs)
 except (UnicodeDecodeError,ValueError,RecursionError) as e:raise ValueError(code) from e
 require(ar.names(b)==FIELDS and b['profileVersion']=='0.1.0' and isinstance(b['toolStations'],list) and isinstance(b['capacities'],list),code)
 scanned=ar.strings(b['scannedStations'],code);tools=ar.strings(b['toolStations'],code) if b['toolStations'] else [];held=[]
 for c in b['capacities']:
  require(ar.names(c)=={'station','units'} and ar.text(c,'station') and type(c['units']) is int and c['units']>1 and c['station'] not in held,code);held.append(c['station'])
 require(set(tools)|set(held)<=set(scanned),code)
 return b
def check(b,hierarchies):
 """Every station is a station of a hierarchy in the same workspace."""
 known={p for h in hierarchies for level in [{n['equipmentInstanceId']:n['equipmentLevel'] for n in h['nodes']}] for i,p in ar.paths(h).items() if level[i]=='WORKCELL_6'}
 require(set(b['scannedStations'])<=known,'station-use.station')
