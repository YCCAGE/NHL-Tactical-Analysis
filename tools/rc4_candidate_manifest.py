"""Explicit KST slate, separate future eligible and locked games. Candidate only."""
import json,datetime,sys,os
from pathlib import Path
from zoneinfo import ZoneInfo
from rc4_source_fallback import get,official_rows,espn_rows,decide,route
UTC=datetime.timezone.utc;KST=ZoneInfo('Asia/Seoul');ET=ZoneInfo('America/New_York')
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
now=datetime.datetime.now(UTC)
day=datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1] else (now.astimezone(KST).date()+datetime.timedelta(days=1))
start=datetime.datetime.combine(day,datetime.time(),KST)
dates=sorted({start.astimezone(ET).date(),(start+datetime.timedelta(days=1,seconds=-1)).astimezone(ET).date()})
rows=[];history={};attempts=[]
for d in dates:
 for kind in ('schedule','score'):
  resp=get('https://api-web.nhle.com/v1/'+kind+'/'+str(d))
  rows.extend(official_rows(resp,kind,day))
  attempts.append({k:v for k,v in resp.items() if k!='payload'})
byid={}
for r in rows:
 k=r['id']
 if k not in byid:byid[k]=r
 else:
  prev=byid[k]
  assert (prev['home'],prev['away'],dt(prev['start']))==(r['home'],r['away'],dt(r['start'])),'official identity conflict'
# No invented IDs on provider failure; explicit external-only unresolved rows.
external=[]
for d in dates:
 resp=get('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates='+d.strftime('%Y%m%d')+'&limit=100')
 external+=espn_rows(resp,day);attempts.append({k:v for k,v in resp.items() if k!='payload'})
external=list({(r['provider_id'],r['home'],r['away'],r['start'],r['phase']):r for r in external}.values())
scope=decide(list(byid.values()),rows,external,datetime.datetime.now(UTC))
fixtures=[]
for r in scope['fixtures']:
 if r['state'] not in ('FRESH_OFFICIAL_PREGAME',):continue
 original=byid[r['id']]
 fixtures.append({'id':r['id'],'home':r['home'],'away':r['away'],'start':r['start'],'official_state':original['raw_state'],'official_source':original['source'],'official_state_observed_at':original['observed_at']})
# Existing DFO collectors accept only one ET slate. Never silently omit cross-date fixtures.
et_dates={dt(f['start']).astimezone(ET).date().isoformat() for f in fixtures}
assert len(et_dates)<=1,'cross-ET-date scope requires per-date lineup collector; no silent omission'
date=next(iter(et_dates),str(dates[0]))
Path('candidate-scope.json').write_text(json.dumps({'target_kst':str(day),'observed_at':now.isoformat(),'scope':scope,'attempts':attempts,'eligible_ids':[f['id'] for f in fixtures]}))
assert fixtures,'no verified future fixture: inspect candidate-scope.json'
# Full season history only from official OFF games, target slate never enters history.
d=datetime.date(now.astimezone(ET).year if now.astimezone(ET).month>=9 else now.astimezone(ET).year-1,9,1)
history_errors=[]
while d<=now.astimezone(ET).date():
 resp=get('https://api-web.nhle.com/v1/schedule/'+str(d))
 if resp['state']!='FETCHED':history_errors.append(str(d));d+=datetime.timedelta(days=7);continue
 for x in resp['payload']['gameWeek']:
  for g in x['games']:
   if g['gameType']==2 and g['gameState']=='OFF' and dt(g['startTimeUTC'])<now and g['id'] not in byid:
    history[g['id']]={'id':g['id'],'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC']}
 d+=datetime.timedelta(days=7)
assert not history_errors,'official history gaps: '+str(history_errors)
teams={f[k] for f in fixtures for k in ('home','away')}
wanted10={t:[g['id'] for g in sorted((g for g in history.values() if t in (g['home'],g['away'])),key=lambda g:g['start'])[-10:]] for t in teams}
m={'observed_at':now.isoformat(),'target_kst':str(day),'date':date,'fixtures':fixtures,'history':history,'wanted':{t:ids[-5:] for t,ids in wanted10.items()},'wanted10':wanted10,'scope':'explicit KST day, future official verified candidates only; entire target slate excluded from historical input'}
Path('live-manifest.json').write_text(json.dumps(m))
print('RC4_CANDIDATE_SCOPE '+json.dumps({'target_kst':str(day),'all_official':len(byid),'eligible':len(fixtures),'external_unmatched':len(scope['unmatched_external']),'history':len(history),'teams':len(teams)}))
