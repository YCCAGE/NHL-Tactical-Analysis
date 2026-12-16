import json,math
from pathlib import Path
r=json.loads(Path('integrated-test.json').read_text())
issues=[];checks=[]
def check(ok,code,detail):
 checks.append({'code':code,'ok':bool(ok),'detail':detail})
 if not ok:issues.append({'code':code,'detail':detail})
games=r['games'];ids={g['fixture']['id'] for g in games}
check(len(games)==6 and len(ids)==6,'FIXTURE_UNIQUE',len(ids))
check(all(v=='COLLECTED' for v in r['status'].values()),'COLLECTOR_STATUS',r['status'])
for g in games:
 f=g['fixture']
 for t in (f['home'],f['away']):
  d=g['teams'].get(t,{})
  for k in ('team','goalie','special','opponent'):check(bool(d.get(k)), 'TEAM_INPUT', [f['id'],t,k])
  a=d.get('team') or {}
  check(a.get('missing_games')==0,'TEAM_HISTORY_COVERAGE',t)
  for k,n in [('last5',5),('last10',10)]:
   w=a.get(k,{})
   check(w.get('n')==n and isinstance(w.get('xgf_pct'),(float,int)) and 0<=w['xgf_pct']<=100,'WINDOW', [t,k])
  s=d.get('special') or {}
  check(s.get('missing')==[] and s.get('pp_opportunities',0)>0 and s.get('pk_opportunities',0)>0,'SPECIAL_COVERAGE',t)
  check(all(x['game'] not in ids for seq in (d.get('goalie') or {}).get('goalie_recent_starts',{}).values() for x in seq),'GOALIE_TARGET_EMBARGO',t)
u=(r.get('unit_data') or {}).get('games',[])
check(bool(u) and not ids.intersection(x['id'] for x in u),'UNIT_TARGET_EMBARGO',len(u))
missing=[x['id'] for x in u if x.get('status')!='DERIVED']
check(not missing,'UNIT_COVERAGE',missing)
eligible=sum(x.get('eligible',0) for x in u);linked=sum(x.get('linked',0) for x in u)
check(eligible>0 and 0<=linked<=eligible,'UNIT_EVENT_COUNTS',[linked,eligible])
check(all(x.get('conservation')=='PASS' for x in u if x.get('status')=='DERIVED'),'UNIT_CONSERVATION',None)
# Explicit unresolved gates: no claims of prediction readiness.
for code in ('AS_OF_SNAPSHOT','LINEUP_AVAILABILITY','UNIT_CLOCK_INDEPENDENT','GOALIE_GSAX_RECONCILED','PREDICTION_VALIDATION'):
 check(False,code,'not established by historical integration')
report={'checks':checks,'issues':issues,'ready':not issues,'scope':'historical quality audit; incomplete inputs do not automatically imply PASS on a matchup'}
Path('quality-audit.json').write_text(json.dumps(report))
print('RC4_QUALITY '+json.dumps({'checks':len(checks),'issues':issues,'ready':report['ready']}))
