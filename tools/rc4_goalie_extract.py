exec(open('tools/rc4_availability_schema.py').read().split('urls=')[0])
from zoneinfo import ZoneInfo
now=datetime.datetime.now(datetime.timezone.utc)
date=now.astimezone(ZoneInfo('America/New_York')).date().isoformat()
import os
if os.environ.get('RC4_LIVE')=='1':date=json.loads(Path('live-manifest.json').read_text())['date']
url='https://www.dailyfaceoff.com/starting-goalies/'+date
p=Parser();b=get(url);p.feed(b.decode('utf8','replace'))
data=None
for s in p.scripts:
 try:
  x=json.loads(s).get('props',{}).get('pageProps',{}).get('data')
  if isinstance(x,list):data=x;break
 except (ValueError,AttributeError):pass
assert data is not None
if os.environ.get('RC4_INTEGRATION_CANDIDATE')=='1':
 m=json.loads(Path('live-manifest.json').read_text())
 games=[{'id':g['id'],'homeTeam':{'abbrev':g['home']},'awayTeam':{'abbrev':g['away']},'startTimeUTC':g['start'],'gameState':g['official_state'],'schedule_date':date} for g in m['fixtures']]
else:
 schedule=json.loads(get('https://api-web.nhle.com/v1/schedule/'+date))
 games=[dict(g, schedule_date=day['date']) for day in schedule['gameWeek'] for g in day['games']]
rows=[];issues=[];teamlinks=set()
for d in data:
 h=d.get('homeTeamAbbreviation');a=d.get('awayTeamAbbreviation')
 candidates=[g for g in games if g['homeTeam']['abbrev']==h and g['awayTeam']['abbrev']==a and g['schedule_date']==date]
 if len(candidates)!=1:issues.append({'pair':[a,h],'reason':'fixture match not unique'});continue
 g=candidates[0];start=datetime.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00'))
 for side in ('home','away'):
  name=d.get(side+'GoalieName');status=d.get(side+'NewsStrengthName');stamp=d.get(side+'NewsCreatedAt')
  state='PROJECTED' if name and str(status).lower() in ('likely','expected','projected','probable') else 'SOURCE_CONFIRMED' if name and str(status).lower()=='confirmed' else 'RETRY_REQUIRED'
  if now>=start or g.get('gameState') not in ('FUT','PRE'):state='NOT_PREGAME'
  if stamp:
   try:
    ts=datetime.datetime.fromisoformat(stamp.replace('Z','+00:00'))
    if ts>now or ts>=start:state='TIME_CONFLICT'
   except (ValueError,TypeError):state='TIME_CONFLICT'
  elif state=='SOURCE_CONFIRMED':state='RETRY_REQUIRED'
  rows.append({'game_id':g['id'],'team':d.get(side+'TeamAbbreviation'),'name':name,'provider_id':d.get(side+'GoalieId'),'status_raw':status,'state':state,'published':stamp,'source':d.get(side+'NewsSourceUrl')})
  slug=d.get(side+'TeamSlug')
  if slug:teamlinks.add(slug)
import unicodedata
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',s or '').casefold() if c.isascii() and c.isalnum())
rosters={}
for row in rows:
 team=row['team']
 if team not in rosters:
  try:rosters[team]=json.loads(get('https://api-web.nhle.com/v1/roster/'+team+'/current'))['goalies']
  except Exception as e:rosters[team]=None
 candidates=[p['id'] for p in (rosters[team] or []) if norm(p['firstName']['default']+' '+p['lastName']['default'])==norm(row['name']) and row['name']]
 row['nhl_id']=candidates[0] if len(candidates)==1 else None
 row['identity_state']='VERIFIED_ROSTER_NAME' if len(candidates)==1 else 'RETRY_REQUIRED'
schemas={}
for slug in ([] if os.environ.get('RC4_LIVE')=='1' else sorted(teamlinks)[:4]):
 try:schemas[slug]=inspect('https://www.dailyfaceoff.com/teams/'+slug+'/line-combinations')
 except Exception as e:schemas[slug]={'state':'RETRY_REQUIRED','error':str(e)}
r={'observed_at':now.isoformat(),'source_date':date,'source':url,'source_hash':hashlib.sha256(b).hexdigest(),'rows':rows,'issues':issues,'line_schema':schemas,'scope':'provider ID only; NHL player ID and independent source confirmation pending'}
Path('goalie-extract.json').write_text(json.dumps(r))
print('RC4_GOALIE_EXTRACT '+json.dumps(r))
