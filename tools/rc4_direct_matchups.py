import json
from pathlib import Path
m=json.loads(Path('live-manifest.json').read_text());l=json.loads(Path('lineup-normalized.json').read_text());h=json.loads(Path('historical-unit-metrics.json').read_text())
def key(g):
 return tuple(g.get('unit_key') or [])
out={}
for f in m['fixtures']:
 home,away=f['home'],f['away']
 hg=l['teams'].get(home,{}).get('groups',{});ag=l['teams'].get(away,{}).get('groups',{})
 candidates=[g for g in h['games'] if g.get('status')=='DERIVED' and 'matchups' in g and {g.get('home'),g.get('away')}=={home,away}]
 expected=[int(i) for i,g in m['history'].items() if {g['home'],g['away']}=={home,away}]
 rows=[]
 for hk,hv in hg.items():
  if not hk.startswith(('f','d')) or not key(hv):continue
  for ak,av in ag.items():
   if not ak.startswith(('f','d')) or not key(av):continue
   samples=[]
   for g in candidates:
    reverse=g['home']!=home
    for r in g['matchups']:
     hids,aids=(r['away_players'],r['home_players']) if reverse else (r['home_players'],r['away_players'])
     if tuple(hids)==key(hv) and tuple(aids)==key(av):
      samples.append({'game_id':g['id'],'toi_seconds':r['toi_seconds'],'home_xg':r['away_xg'] if reverse else r['home_xg'],'away_xg':r['home_xg'] if reverse else r['away_xg']})
   if samples:rows.append({'home_group':hk,'away_group':ak,'samples':samples,'toi_seconds':sum(r['toi_seconds'] for r in samples),'home_xg':sum(r['home_xg'] for r in samples),'away_xg':sum(r['away_xg'] for r in samples)})
 out[str(f['id'])]={'home':home,'away':away,'expected_h2h_games':expected,'derived_h2h_games':[g['id'] for g in candidates],'exact_current_opposing_units':rows,'state':'PARTIAL_CLOCK_UNVERIFIED' if rows else 'NO_PRIOR_MATCHUP' if not expected else 'RETRY_REQUIRED' if len(candidates)<len(expected) else 'NO_EXACT_SAMPLE','scope':'observed historical simultaneous on-ice units, no assertion of future deployment; overlapping categories not additive'}
Path('direct-matchups.json').write_text(json.dumps(out))
print('RC4_DIRECT_MATCHUPS '+json.dumps({i:{'expected':len(v['expected_h2h_games']),'derived':len(v['derived_h2h_games']),'pairs':len(v['exact_current_opposing_units']),'state':v['state']} for i,v in out.items()}))
