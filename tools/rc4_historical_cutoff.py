import json,csv,io,zipfile,collections,datetime,math
from pathlib import Path
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
cut='2026-11-30T17:59:00Z'
target=json.loads(Path('verification/postgame/2026-12-01.json').read_text())['games']
# Only expose identities and scheduled start from target records.
fixtures=[{k:g[k] for k in ('id','home','away','start')} for g in target]
ids=set(g['id'] for g in fixtures)
history={}
day=datetime.date(2026,10,1)
while day<=datetime.date(2026,11,30):
 s=json.loads(get('https://api-web.nhle.com/v1/schedule/'+str(day)))
 for d in s['gameWeek']:
  for g in d['games']:
   # conservative whole-day embargo: exclude November 30 UTC games
   if g['startTimeUTC']<'2026-11-30T00:00:00Z' and g['gameType']==2 and g['gameState']=='OFF':
    history[g['id']]={'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC']}
 day+=datetime.timedelta(days=7)
assert not ids.intersection(history)
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
lookup={str(i)[-5:]:i for i in history};lookup.update({str(i):i for i in history})
stats=collections.defaultdict(lambda:collections.defaultdict(lambda:[0.,0.]))
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'))
 assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
   gid=lookup.get(r['game_id'])
   if gid is None:continue
   if int(r['period'])>3 or float(r['homeSkatersOnIce'])!=5 or float(r['awaySkatersOnIce'])!=5 or float(r['homeEmptyNet']) or float(r['awayEmptyNet']):continue
   g=history[gid];team=r['teamCode'];assert team in (g['home'],g['away'])
   other=g['away'] if team==g['home'] else g['home']
   x=float(r['xGoal']);assert math.isfinite(x) and 0<=x<=1
   stats[team][gid][0]+=x;stats[other][gid][1]+=x
def summarize(team):
 expected={i for i,g in history.items() if team in (g['home'],g['away'])}
 games=sorted(stats[team],key=lambda i:history[i]['start'])
 def window(seq):
  a=sum(stats[team][i][0] for i in seq);b=sum(stats[team][i][1] for i in seq)
  return {'n':len(seq),'xgf_pct':round(100*a/(a+b),2) if a+b else None}
 return {'season':window(games),'last10':window(games[-10:]),'last5':window(games[-5:]),'missing_games':len(expected-set(games))}
report={'cutoff':cut,'embargo':'exclude all Nov 30 UTC starts; retrospective revised source, not archived as-of snapshot','history_games':len(history),'fixtures':fixtures,'teams':{t:summarize(t) for t in sorted({g[k] for g in fixtures for k in ('home','away')})},'source':'MoneyPuck.com / NHL','scope':'team 5v5 only, no picks'}
Path('pregame.json').write_text(json.dumps(report))
print('RC4_PREGAME '+json.dumps(report))
assert all(v['season']['n']>0 for v in report['teams'].values())
