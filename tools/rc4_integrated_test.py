import json,subprocess,sys,datetime
from pathlib import Path
# Historical integration smoke test, not a live daily collector.
steps=[('team','rc4_historical_cutoff.py','pregame.json'),('goalie','rc4_historical_context.py','historical-context.json'),('special','rc4_special_teams.py','special-teams.json'),('opponent','rc4_opponent.py','opponent.json'),('units','rc4_historical_unit_metrics.py','historical-unit-metrics.json')]
out={};status={}
for name,script,file in steps:
 p=Path(file);p.unlink(missing_ok=True)
 r=subprocess.run([sys.executable,'tools/'+script],timeout=900)
 if r.returncode==0 and p.exists():
  out[name]=json.loads(p.read_text());status[name]='COLLECTED'
 else:status[name]='RETRY_REQUIRED'
fixtures=out.get('team',{}).get('fixtures',[])
games=[]
for g in fixtures:
 item={'fixture':g,'teams':{}}
 for t in (g['home'],g['away']):
  item['teams'][t]={k:out[k].get('teams',{}).get(t) for k in ('team','goalie','special','opponent') if k in out}
 games.append(item)
report={'mode':'historical integration smoke test','generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':status,'games':games,'unit_data':out.get('units'),'limitations':['not live','not archived as-of snapshot','lineup and injury data absent','unit clock validation pending','no predictions']}
Path('integrated-test.json').write_text(json.dumps(report))
print('RC4_INTEGRATED '+json.dumps({'status':status,'games':len(games),'bytes':Path('integrated-test.json').stat().st_size}))
assert len(games)==6 and all(v=='COLLECTED' for v in status.values())
