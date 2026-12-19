import datetime,json
from pathlib import Path
from zoneinfo import ZoneInfo
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
now=datetime.datetime.now(datetime.timezone.utc)
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
today=now.astimezone(ZoneInfo('America/New_York')).date()
def schedule(day):
 return json.loads(get('https://api-web.nhle.com/v1/schedule/'+str(day)))['gameWeek']
week=schedule(today)
future=[(d['date'],g) for d in week for g in d['games'] if g['gameType']==2 and g['gameState'] in ('FUT','PRE') and dt(g['startTimeUTC'])>now]
assert future,'no upcoming regular season fixture in schedule window'
date=min(future,key=lambda x:dt(x[1]['startTimeUTC']))[0]
def row(g):return {'id':g['id'],'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC'],'official_state':g['gameState'],'official_source':'https://api-web.nhle.com/v1/schedule/'+str(dt(g['startTimeUTC']).astimezone(ZoneInfo('America/New_York')).date())}
fixtures=[dict(row(g),official_state_observed_at=now.isoformat()) for d,g in future if d==date]
history={}
day=datetime.date(today.year if today.month>=9 else today.year-1,9,1)
while day<=today:
 for d in schedule(day):
  for g in d['games']:
   if g['gameType']==2 and g['gameState']=='OFF' and dt(g['startTimeUTC'])<now:
    history[g['id']]=row(g)
 day+=datetime.timedelta(days=7)
assert not {g['id'] for g in fixtures}.intersection(history)
teams=sorted({g[k] for g in fixtures for k in ('home','away')})
wanted={t:[g['id'] for g in sorted((g for g in history.values() if t in (g['home'],g['away'])),key=lambda g:g['start'])[-5:]] for t in teams}
r={'observed_at':now.isoformat(),'date':date,'fixtures':fixtures,'history':history,'wanted':wanted,'scope':'upcoming ET schedule slate; OFF games only; full regular-season history available from September; latest five for unit computation'}
Path('live-manifest.json').write_text(json.dumps(r))
print('RC4_LIVE_MANIFEST '+json.dumps({'date':date,'fixtures':fixtures,'wanted':wanted,'history_count':len(history)}))
