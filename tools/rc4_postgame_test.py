import urllib.request,json,datetime,time,hashlib
from pathlib import Path
def get(url):
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research'}),timeout=30) as f:b=f.read(15000001)
   assert len(b)<=15000000
   return json.loads(b),hashlib.sha256(b).hexdigest()
  except Exception:
   if i==2:raise
   time.sleep(2)
base='https://api-web.nhle.com/v1/'
day=datetime.date(2026,12,1)
s,_=get(base+'schedule/2026-11-30')
games=[g for d in s['gameWeek'] for g in d['games'] if datetime.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00')).astimezone(datetime.timezone(datetime.timedelta(hours=9))).date()==day]
assert games
out=[]
for g in games:
 id=g['id'];r={'id':id,'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC'],'state':g['gameState']}
 for endpoint in ['boxscore','play-by-play']:
  try:
   x,h=get(base+f'gamecenter/{id}/{endpoint}')
   if endpoint=='boxscore':
    r['box']={'sha256':h,'home_score':x['homeTeam']['score'],'away_score':x['awayTeam']['score'],'state':x['gameState']}
   else:
    plays=x['plays']; goals=[p for p in plays if p.get('typeDescKey')=='goal' and p['periodDescriptor']['number']<=3]
    r['pbp']={'sha256':h,'events':len(plays),'regulation_goals':len(goals),'home_regulation':sum(p.get('details',{}).get('eventOwnerTeamId')==x['homeTeam']['id'] for p in goals),'away_regulation':sum(p.get('details',{}).get('eventOwnerTeamId')==x['awayTeam']['id'] for p in goals)}
  except Exception as e:r[endpoint+'_error']=str(e)
 out.append(r)
report={'date_kst':str(day),'games':out,'scope':'official postgame factual summary; no pregame reconstruction'}
Path('postgame.json').write_text(json.dumps(report,separators=(',',':')))
print('RC4_POSTGAME '+Path('postgame.json').read_text())
assert all('box' in r and 'pbp' in r for r in out)
