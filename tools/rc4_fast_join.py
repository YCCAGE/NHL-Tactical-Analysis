import json,time,collections
from pathlib import Path
start=time.perf_counter()
# Offline indexed join: historical cache must be prepared before final refresh.
def index(history):
 out=collections.defaultdict(list)
 for g in history['games']:
  if g.get('status')!='DERIVED':continue
  for u in g.get('units',[]):
   out[(u['kind'],tuple(sorted(u['players'])))].append((g['id'],u))
 return out
def join(lineups,history,wanted=None):
 idx=index(history);out={}
 for team,v in lineups['teams'].items():
  out[team]={}
  for key,g in v['groups'].items():
   if not key.startswith(('f','d')):continue
   ids=g.get('unit_key')
   if not ids:out[team][key]={'state':'RETRY_REQUIRED'};continue
   allowed=set(wanted.get(team,[])) if wanted is not None else None
   hits=[(i,u) for i,u in idx.get((key[0].upper(),tuple(ids)),[]) if u.get('team_abbrev')==team and (allowed is None or i in allowed)]
   toi=sum(u['toi_seconds'] for _,u in hits)
   out[team][key]={'state':'DERIVED_PARTIAL' if hits else 'NO_EXACT_SAMPLE','games':len(set(i for i,_ in hits)),'game_ids':sorted(set(i for i,_ in hits)),'sample_scope':'team_recent_requested_games' if wanted is not None else 'available_test_cache','toi_seconds':toi,'xgf':sum(u['xgf'] for _,u in hits),'xga':sum(u['xga'] for _,u in hits),'per_game':[{'game_id':i,'toi_seconds':u['toi_seconds'],'xgf':u['xgf'],'xga':u['xga']} for i,u in hits]}
 return out
# Synthetic correctness and timing test only, not NHL observations.
h={'games':[{'id':1,'status':'DERIVED','units':[{'kind':'F','team_abbrev':'TEST','players':[3,2,1],'toi_seconds':90,'xgf':.2,'xga':.1}]}]}
l={'teams':{'TEST':{'groups':{'f1':{'unit_key':[1,2,3]},'f2':{'unit_key':[1,2,4]},'d1':{'unit_key':None}}}}}
r=join(l,h);assert r['TEST']['f1']['toi_seconds']==90 and r['TEST']['f2']['state']=='NO_EXACT_SAMPLE' and r['TEST']['d1']['state']=='RETRY_REQUIRED'
print('RC4_FAST_JOIN '+json.dumps({'synthetic':'PASS','elapsed_ms':(time.perf_counter()-start)*1000}))
if Path('lineup-normalized.json').exists() and Path('historical-unit-metrics.json').exists():
 t=time.perf_counter(); wanted=json.loads(Path('live-manifest.json').read_text())['wanted'] if Path('live-manifest.json').exists() else None; result=join(json.loads(Path('lineup-normalized.json').read_text()),json.loads(Path('historical-unit-metrics.json').read_text()),wanted); Path('joined-units.json').write_text(json.dumps(result)); print('RC4_JOIN '+json.dumps({'elapsed_ms':(time.perf_counter()-t)*1000,'result':result}))
