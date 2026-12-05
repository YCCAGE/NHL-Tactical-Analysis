import json,collections,datetime,concurrent.futures
from pathlib import Path
exec(Path('tools/rc4_historical_cutoff.py').read_text().split('b=get(')[0])
teams=sorted({g[k] for g in fixtures for k in ('home','away')})
seqs={t:sorted((i for i,g in history.items() if t in (g['home'],g['away'])),key=lambda i:history[i]['start'])[-10:] for t in teams}
def fetch(i):
 b=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/boxscore'))
 h,a=b['homeTeam'],b['awayTeam']
 if all('powerPlayConversion' in t for t in (h,a)):
  return i,[{'category':'powerPlay','homeValue':h['powerPlayConversion'],'awayValue':a['powerPlayConversion']}]
 b=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/right-rail'))
 return i,b.get('teamGameStats',b.get('summary',{}).get('teamGameStats',[]))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 data=dict(pool.map(fetch,sorted(set(sum(seqs.values(),[])))))
def parse(s):
 a,b=map(int,s.split('/'));assert 0<=a<=b;return a,b
out={}
for t,seq in seqs.items():
 pp=[0,0];against=[0,0];missing=[]
 for i in seq:
  try:
   r=next(r for r in data[i] if r['category'] in ('powerPlay','powerPlayGoals'))
   h,a=parse(r['homeValue']),parse(r['awayValue'])
   own,opp=(h,a) if history[i]['home']==t else (a,h)
   for k in (0,1):pp[k]+=own[k];against[k]+=opp[k]
  except (StopIteration,KeyError,ValueError,AssertionError,AttributeError,TypeError):missing.append(i)
 out[t]={'pp_goals':pp[0],'pp_opportunities':pp[1],'pp_pct':round(100*pp[0]/pp[1],2) if pp[1] else None,'pk_pct':round(100*(1-against[0]/against[1]),2) if against[1] else None,'pk_goals_against':against[0],'pk_opportunities':against[1],'missing':missing}
 for f in fixtures:
  if t in (f['home'],f['away']):
   dt=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
   out[t]['hours_since_previous_start']=round((dt(f['start'])-dt(history[seq[-1]]['start'])).total_seconds()/3600,2)
   out[t]['previous_venue_team']=history[seq[-1]]['home']
report={'teams':out,'unique_games':len(data),'scope':'official full-game PP/PK rates, start-to-start hours not actual rest, conservative historical embargo'}
Path('special-teams.json').write_text(json.dumps(report))
print('RC4_SPECIAL '+json.dumps(report))
assert all(not v['missing'] for v in out.values())
