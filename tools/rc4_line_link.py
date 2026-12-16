import json,csv,io,zipfile,collections,math
from pathlib import Path
# Reuse verified download and shift reconstruction helpers without executing their report.
src=Path('tools/rc4_units.py').read_text().split('games=json.loads')[0]
exec(src)
games=json.loads(Path('verification/postgame/2026-12-01.json').read_text())['games']
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'))
 assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  rows=list(csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')))
out=[]
for g in games:
 gid=g['id'];box=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore'));shifts=json.loads(get(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}'))['data']
 teams=[box[s]['id'] for s in ('homeTeam','awayTeam')];pos={}
 for side,team in zip(('homeTeam','awayTeam'),teams):
  for group,players in box['playerByGameStats'][side].items():
   for p in players:pos[(team,p['playerId'])]=group
 ice=collections.defaultdict(set)
 for p in shifts:
  k=(p.get('teamId'),p.get('playerId'));period=p.get('period')
  if k not in pos or period not in (1,2,3) or not p.get('startTime') or not p.get('endTime'):continue
  a,b=sec(p['startTime']),sec(p['endTime'])
  if 0<=a<b<=1200:
   for t in range(a,b):ice[(k[0],period,t)].add(k[1])
 def units(period,t):
  result=[]
  for team in teams:
   u=ice[(team,period,t)]
   if len(u)!=6 or sum(pos[(team,p)]=='goalies' for p in u)!=1:return None
   fw=tuple(sorted(p for p in u if pos[(team,p)]=='forwards'));df=tuple(sorted(p for p in u if pos[(team,p)]=='defense'))
   if len(fw)!=3 or len(df)!=2:return None
   result.append((fw,df))
  return result
 toi=collections.Counter();metrics=collections.defaultdict(lambda:[0.,0.,0,0])
 for period in (1,2,3):
  for t in range(1200):
   u=units(period,t)
   if u:
    for team,(fw,df) in zip(teams,u):
     for kind,ids in [('F',fw),('D',df)]:toi[(team,kind,ids)]+=1
 total=[0.,0.];matched=[0.,0.];eligible=linked=0;ambiguous=0
 for r in rows:
  if r['game_id'] not in (str(gid),str(gid)[-5:]):continue
  if int(r['period'])>3 or float(r['homeSkatersOnIce'])!=5 or float(r['awaySkatersOnIce'])!=5 or float(r['homeEmptyNet'])!=0 or float(r['awayEmptyNet'])!=0:continue
  x=float(r['xGoal']);assert math.isfinite(x) and 0<=x<=1
  side=0 if r['teamCode']==g['home'] else 1 if r['teamCode']==g['away'] else None
  assert side is not None
  total[side]+=x;eligible+=1
  t=int(float(r['time']))-(int(r['period'])-1)*1200
  if not 0<t<1200:ambiguous+=1;continue
  u=units(int(r['period']),t);prev=units(int(r['period']),t-1)
  if not u or u!=prev:ambiguous+=1;continue
  linked+=1;matched[side]+=x
  for i,(fw,df) in enumerate(u):
   for kind,ids in [('F',fw),('D',df)]:
    m=metrics[(teams[i],kind,ids)];idx=0 if i==side else 1;m[idx]+=x;m[idx+2]+=1
 for i,team in enumerate(teams):
  for kind in ('F','D'):
   assert abs(sum(v[0] for k,v in metrics.items() if k[:2]==(team,kind))-matched[i])<1e-7
   assert abs(sum(v[1] for k,v in metrics.items() if k[:2]==(team,kind))-matched[1-i])<1e-7
 out.append({'id':gid,'eligible':eligible,'linked':linked,'ambiguous':ambiguous,'conservation':'PASS','units_with_events':len(metrics),'toi_units':len(toi),'clock_assumption':'cumulative game seconds; requires independent event match','xg_coverage':[round(matched[i]/total[i],4) if total[i] else None for i in range(2)]})
report={'games':out,'source':'MoneyPuck.com and NHL','scope':'coverage and conservation test only; no raw xG redistribution'}
Path('line-link.json').write_text(json.dumps(report))
print('RC4_LINE_LINK '+json.dumps(report))
assert all(g['eligible']>0 and g['linked']>0 for g in out)
