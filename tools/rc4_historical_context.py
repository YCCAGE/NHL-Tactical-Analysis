import json,collections,concurrent.futures,datetime
from pathlib import Path
exec(Path('tools/rc4_historical_cutoff.py').read_text().split('b=get(')[0])
teams=sorted({g[k] for g in fixtures for k in ('home','away')})
wanted=set()
for t in teams:
 seq=sorted((i for i,g in history.items() if t in (g['home'],g['away'])),key=lambda i:history[i]['start'])
 wanted.update(seq[-10:])
def fetch(i):
 b=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/boxscore'))
 p=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/play-by-play'))
 return i,b,p
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 data=dict((i,(b,p)) for i,b,p in pool.map(fetch,sorted(wanted)))
out={}
for t in teams:
 seq=sorted((i for i,g in history.items() if t in (g['home'],g['away'])),key=lambda i:history[i]['start'])[-10:]
 starts=collections.defaultdict(list);pp=[0,0];pk=[0,0];reg=[]
 for i in seq:
  b,p=data[i];side='homeTeam' if history[i]['home']==t else 'awayTeam';opp='awayTeam' if side=='homeTeam' else 'homeTeam';tid=b[side]['id'];oid=b[opp]['id']
  for g in b['playerByGameStats'][side]['goalies']:
   if g.get('starter') is True:starts[g['playerId']].append({'game':i,'name':g['name']['default'],'saves':g.get('saves'),'shots':g.get('shotsAgainst'),'ga':g.get('goalsAgainst')})
  goals=collections.Counter()
  for e in p['plays']:
   if e.get('periodDescriptor',{}).get('number',99)>3:continue
   if e.get('typeDescKey')=='goal':goals[e.get('details',{}).get('eventOwnerTeamId')]+=1
  reg.append({'game':i,'gf':goals[tid],'ga':goals[oid],'venue':side})
 out[t]={'last10_games':len(seq),'goalie_recent_starts':{str(k):v[-3:] for k,v in starts.items()},'regulation':reg,'last_start':history[seq[-1]]['start']}
report={'source':'NHL official boxscore and play-by-play','unique_games':len(data),'teams':out,'scope':'historical actual starts, not target projected starters; PP/PK not yet calculated'}
Path('historical-context.json').write_text(json.dumps(report))
print('RC4_CONTEXT '+json.dumps(report))
