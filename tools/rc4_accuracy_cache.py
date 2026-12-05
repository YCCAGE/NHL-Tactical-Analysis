"""Accuracy-first cache dependency audit. Fixed historical input; no target outcomes."""
import json,datetime,collections,time,sys,math
from pathlib import Path
from rc4_durable_store import verify,canonical,digest
ENTRY={'path':'data/snapshots/slates/2026-12-03/e70c278dd89fe768b9e462b476a602d966e125a22ec0f1960818137d558e8f34.json','sha256':'e70c278dd89fe768b9e462b476a602d966e125a22ec0f1960818137d558e8f34','bytes':528290}
REF='03b78e66ff2a627b8f96ff500e2c1e484b250673'
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def reusable(record,ref,expected,cutoff,fixture_ids):
 if not record or not ref:return 'MISSING'
 if record.get('id')!=expected.get('id') or record['id'] in fixture_ids:return 'SCOPE_CONFLICT'
 if digest(canonical(record))!=ref['sha256']:return 'HASH_CONFLICT'
 if not record.get('observed_at') or dt(record['observed_at'])>cutoff:return 'OBSERVATION_AFTER_CUTOFF_OR_UNKNOWN'
 if {k:v for k,v in record.items() if k not in ('units','matchups')}!=expected:return 'DEPENDENCY_VERSION_MISMATCH'
 if record.get('status')!='DERIVED':return 'RETRY_REQUIRED'
 if record.get('conservation')!='PASS':return 'CONSERVATION_UNVERIFIED'
 return 'REUSABLE_HISTORICAL_ONLY'
def ukey(u):return (u['team_abbrev'],u['kind'],tuple(sorted(u['players'])))
def aggregate(hits):
 hits=sorted(hits,key=lambda z:z[0])
 return {'state':'DERIVED_PARTIAL' if hits else 'NO_EXACT_SAMPLE','game_ids':sorted({i for i,_ in hits}),'toi_seconds':sum(u['toi_seconds'] for _,u in hits),'xgf':sum(u['xgf'] for _,u in hits),'xga':sum(u['xga'] for _,u in hits),'per_game':[{'game_id':i,'toi_seconds':u['toi_seconds'],'xgf':u['xgf'],'xga':u['xga']} for i,u in hits]}
def norm_join(x):
 if not x:return None
 return {k:(sorted(x[k],key=lambda v:v['game_id']) if k=='per_game' else sorted(x[k]) if k=='game_ids' else x[k]) for k in ('state','game_ids','toi_seconds','xgf','xga','per_game') if k in x}
def same(a,b):
 if isinstance(a,(int,float)) and isinstance(b,(int,float)):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
 if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
 if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
 return a==b
def synthetic():
 at=dt('2026-12-03T20:00:00Z')
 r={'id':1,'status':'DERIVED','conservation':'PASS','observed_at':'2026-12-03T10:00:00Z','units':[]}
 e={k:v for k,v in r.items() if k!='units'}
 ref={'sha256':digest(canonical(r))}
 assert reusable(r,ref,e,at,set())=='REUSABLE_HISTORICAL_ONLY'
 assert reusable(r,ref,e,at,{1})=='SCOPE_CONFLICT'
 assert reusable(r,dict(ref,sha256='0'*64),e,at,set())=='HASH_CONFLICT'
 assert reusable(r,ref,dict(e,conservation='FAIL'),at,set())=='DEPENDENCY_VERSION_MISMATCH'
 assert reusable(r,ref,e,dt('2026-12-03T09:00:00Z'),set())=='OBSERVATION_AFTER_CUTOFF_OR_UNKNOWN'
 q=dict(r,status='RETRY_REQUIRED');assert reusable(q,{'sha256':digest(canonical(q))},{k:v for k,v in q.items() if k!='units'},at,set())=='RETRY_REQUIRED'
synthetic()
root=Path(sys.argv[1]);index=json.loads((root/'data/index.json').read_text());p=verify(root,ENTRY)
cutoff=dt(p['published_at']);targets={f['id'] for f in p['fixtures']};assert len(targets)==12
assert cutoff<min(dt(f['start']) for f in p['fixtures'])
# Pinned data revision only: never read postgame or later index pointers.
deps={};sides=[];issues=[]
for f in p['fixtures']:
 for team,v in f['teams'].items():
  req=v['requested_game_ids'];assert len(req)==len(set(req)) and not set(req)&targets
  exp={r['id']:r for r in v['historical_coverage']};assert set(exp)<=set(req)
  usable={};checks=[]
  for i in req:
   ref=index.get('unit_cache',{}).get(str(i));r=None;error=None
   if ref:
    try:
     if i not in deps:deps[i]=verify(root,ref)
     r=deps[i]
    except Exception as ex:error=str(ex)[:200] or type(ex).__name__
   state='READBACK_FAILED' if error else reusable(r,ref,exp.get(i,{}),cutoff,targets) if i in exp else 'SNAPSHOT_COVERAGE_ABSENT'
   if state=='REUSABLE_HISTORICAL_ONLY' and team not in (r.get('home'),r.get('away')):state='TEAM_SCOPE_CONFLICT'
   checks.append({'id':i,'state':state,'ref':ref,'error':error})
   if state=='REUSABLE_HISTORICAL_ONLY':usable[i]=r
  sides.append({'id':f['id'],'team':team,'requested':req,'checks':checks,'usable':usable,'groups':(v.get('projected_lineup') or {}).get('groups',{}),'original':v.get('historical_unit_metrics') or {}})
# Measure only duplicate computation; both modes see exactly the same validated inputs.
t=time.perf_counter();reference={}
for s in sides:
 for k,g in s['groups'].items():
  if not k.startswith(('f','d')) or not g.get('unit_key'):continue
  key=(s['team'],k[0].upper(),tuple(sorted(g['unit_key'])))
  hits=[(i,u) for i,r in s['usable'].items() for u in r.get('units',[]) if ukey(u)==key]
  reference[(s['id'],s['team'],k)]=aggregate(hits)
reference_ms=(time.perf_counter()-t)*1000
t=time.perf_counter();idx=collections.defaultdict(list)
for i,r in deps.items():
 if r.get('status')!='DERIVED':continue
 for u in r.get('units',[]):idx[ukey(u)].append((i,u))
indexed={};comparisons=[]
for s in sides:
 for k,g in s['groups'].items():
  if not k.startswith(('f','d')) or not g.get('unit_key'):continue
  key=(s['team'],k[0].upper(),tuple(sorted(g['unit_key'])))
  result=aggregate([(i,u) for i,u in idx[key] if i in s['usable']])
  rk=(s['id'],s['team'],k);indexed[rk]=result
  assert same(reference[rk],result),'index changed actual evidence'
  orig=norm_join(s['original'].get(k))
  comparisons.append({'fixture':s['id'],'team':s['team'],'group':k,'source':result,'published_match':same(orig,result),'published':orig if not same(orig,result) else None})
indexed_ms=(time.perf_counter()-t)*1000
# Morning audit distinguishes cache publication from actual new lineup/goalie observations.
review_time=dt('2026-12-03T23:25:41.443Z')
ages={k:(review_time-dt(p[k])).total_seconds() if p.get(k) else None for k in ('published_at','observed_at','lineup_observed_at','goalie_observed_at','context_observed_at','goalie_xg_observed_at')}
# Always require fresh external verification of volatile facts, no arbitrary expiry shortcut.
for s in sides:
 s.pop('usable');s.pop('groups');s.pop('original')
 s['volatile_fields']={k:'FRESH_EXTERNAL_CHECK_REQUIRED' for k in ('official_state','starter','injuries_scratches','lineup','pp_pk_roles')}
report={'state':'FIXED_INPUT_TEST_ONLY','snapshot':ENTRY,'data_commit':REF,'historical_cutoff':cutoff.isoformat(),'morning_review_at':review_time.isoformat(),'snapshot_age_seconds':ages,'sides':sides,'comparisons':comparisons,'limitations':['cache equivalence is not correctness of underlying model or clock','old immutable snapshot is not current lineup','do not reuse historical calculations without checking source corrections and recent scope','no target-game results, no new picks, no actual Work speed measurement'],'synthetic':'PASS'}
Path('accuracy-cache-audit.json').write_text(json.dumps(report))
print('RC4_ACCURACY_CACHE '+json.dumps({'fixtures':len(targets),'sides':len(sides),'unique_dependencies_read':len(deps),'dependency_states':dict(collections.Counter(x['state'] for s in sides for x in s['checks'])),'group_comparisons':len(comparisons),'reference_index_equivalent':True,'published_match':sum(x['published_match'] for x in comparisons),'published_different':sum(not x['published_match'] for x in comparisons),'reference_ms':reference_ms,'indexed_ms':indexed_ms,'snapshot_age_seconds':ages,'volatile_checks_required':len(sides)*5}))
assert comparisons and all(s['volatile_fields']['starter']=='FRESH_EXTERNAL_CHECK_REQUIRED' for s in sides)
