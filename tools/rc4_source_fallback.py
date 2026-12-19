"""Independent source routing test. Never treats a cached state as current."""
import json,datetime,urllib.request,concurrent.futures,hashlib,time,sys
from pathlib import Path
from zoneinfo import ZoneInfo
from rc4_durable_store import verify
UTC=datetime.timezone.utc
KST=ZoneInfo('Asia/Seoul')
ET=ZoneInfo('America/New_York')
BASE='https://api-web.nhle.com/v1/'
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def now():return datetime.datetime.now(UTC)
def get(url,disabled=False):
 if disabled:return {'url':url,'state':'INJECTED_FAILURE','observed_at':now().isoformat()}
 errors=[]
 for attempt in range(2):
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'RC4 personal research','Accept':'application/json'})
   with urllib.request.urlopen(req,timeout=8) as f:
    raw=f.read(12000001)
    if len(raw)>12000000:raise ValueError('response exceeds cap')
   return {'url':url,'state':'FETCHED','observed_at':now().isoformat(),'sha256':hashlib.sha256(raw).hexdigest(),'payload':json.loads(raw)}
  except Exception as e:errors.append(type(e).__name__+': '+str(e)[:200])
 return {'url':url,'state':'RETRY_REQUIRED','observed_at':now().isoformat(),'errors':errors}
def nhl_row(g):
 return {'id':int(g['id']),'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':dt(g['startTimeUTC']).isoformat(),'raw_state':g['gameState'],'game_type':g.get('gameType')}
def official_rows(resp,kind,day):
 if resp['state']!='FETCHED':return []
 try:
  p=resp['payload']
  if kind=='schedule':raw=[g for d in p['gameWeek'] for g in d['games']]
  elif kind=='score':raw=p['games']
  else:raw=[p]
  rows=[nhl_row(g) for g in raw if g.get('gameType',2)==2]
  return [dict(r,source=resp['url'],observed_at=resp['observed_at'],source_sha256=resp['sha256'],source_kind=kind) for r in rows if dt(r['start']).astimezone(KST).date()==day]
 except (KeyError,ValueError,TypeError) as e:
  resp['state']='SCHEMA_FAILURE';resp['errors']=[str(e)[:200]];return []
ESPN={'ANA':'ANA','ARI':'ARI','BOS':'BOS','BUF':'BUF','CAR':'CAR','CBJ':'CBJ','CGY':'CGY','CHI':'CHI','COL':'COL','DAL':'DAL','DET':'DET','EDM':'EDM','FLA':'FLA','LA':'LAK','LAK':'LAK','MIN':'MIN','MTL':'MTL','NJ':'NJD','NJD':'NJD','NSH':'NSH','NYI':'NYI','NYR':'NYR','OTT':'OTT','PHI':'PHI','PIT':'PIT','SEA':'SEA','SJ':'SJS','SJS':'SJS','STL':'STL','TB':'TBL','TBL':'TBL','TOR':'TOR','UTA':'UTA','UTAH':'UTA','VAN':'VAN','VGK':'VGK','WPG':'WPG','WSH':'WSH','WAS':'WSH'}
def espn_rows(resp,day):
 if resp['state']!='FETCHED':return []
 try:
  out=[]
  for e in resp['payload']['events']:
   c=e['competitions'][0]
   start=dt(c['date'])
   if start.astimezone(KST).date()!=day:continue
   teams={x['homeAway']:ESPN.get(x['team']['abbreviation']) for x in c['competitors']}
   if set(teams)!={'home','away'} or not all(teams.values()):continue
   status=c['status']['type']
   out.append({'provider_id':e['id'],'home':teams['home'],'away':teams['away'],'start':start.isoformat(),'raw_state':status.get('name'),'phase':status.get('state'),'completed':status.get('completed'),'source':resp['url'],'observed_at':resp['observed_at'],'source_sha256':resp['sha256']})
  return out
 except (KeyError,ValueError,TypeError,IndexError) as e:
  resp['state']='SCHEMA_FAILURE';resp['errors']=[str(e)[:200]];return []
def key(r):return r['home'],r['away'],dt(r['start'])
def decide(cached,official,external,at):
 out=[]; used=set()
 for f in cached:
  matches=[r for r in official if r['id']==f['id']]
  exact=[r for r in matches if key(r)==key(f)]
  es=[r for r in external if key(r)==key(f)]
  es_other=[r for r in external if (r['home'],r['away'])==(f['home'],f['away']) and key(r)!=key(f)]
  expired=dt(f['start'])<=at
  # Raw official state must agree in eligibility, not necessarily FUT vs PRE.
  phases={r['raw_state'] in ('FUT','PRE') for r in exact}
  conflict=len(exact)!=len(matches) or len(phases)>1 or len(es)>1 or bool(es_other) or any(r['phase']!='pre' or r['completed'] is not False for r in es)
  if expired:state='LOCKED_TIME'
  elif conflict:state='CONFLICT_RECHECK'
  elif exact and phases=={True}:state='FRESH_OFFICIAL_PREGAME'
  elif exact:state='OFFICIAL_NOT_PREGAME'
  elif len(es)==1 and es[0]['phase']=='pre' and es[0]['completed'] is False:state='EXTERNAL_PRE_WITH_CACHED_ID_OFFICIAL_UNVERIFIED'
  else:state='RETRY_REQUIRED'
  out.append({'id':f['id'],'home':f['home'],'away':f['away'],'start':f['start'],'state':state,'official':matches,'external':es,'external_time_conflicts':es_other,'cached_id_only':not bool(exact),'freeze_gate':'CANDIDATE_RECHECK_BEFORE_LOCK' if state=='FRESH_OFFICIAL_PREGAME' else 'NOT_PROVEN'})
  used.update(r['provider_id'] for r in es)
 # Report new or rescheduled official IDs; do not silently accept cache scope as complete.
 unknown={r['id'] for r in official}-{f['id'] for f in cached}
 unmatched=[r for r in external if r['provider_id'] not in used]
 return {'fixtures':out,'unlisted_official_ids':sorted(unknown),'unmatched_external':unmatched}
def route(day,cached,mode):
 start=datetime.datetime.combine(day,datetime.time(),KST)
 dates=sorted({start.astimezone(ET).date(),(start+datetime.timedelta(days=1,seconds=-1)).astimezone(ET).date()})
 urls=[('schedule',BASE+'schedule/'+str(d)) for d in dates]+[('score',BASE+'score/'+str(d)) for d in dates]+[('espn','https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates='+d.strftime('%Y%m%d')+'&limit=100') for d in dates]
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  responses=list(pool.map(lambda z:get(z[1],z[0] in ({'schedule'} if mode=='primary_down' else {'schedule','score'} if mode=='official_down' else set())),urls))
 official=[];external=[]
 for (kind,_),resp in zip(urls,responses):
  if kind=='espn':external+=espn_rows(resp,day)
  else:official+=official_rows(resp,kind,day)
 # Dedup ESPN provider ID only if identical state and identity; preserve conflicting variants.
 external=list({(r['provider_id'],key(r),r['raw_state'],r['phase'],r['completed']):r for r in external}.values())
 if mode!='official_down':
  missing=[f for f in cached if not any(r['id']==f['id'] and key(r)==key(f) for r in official)]
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
   extra=list(pool.map(lambda f:get(BASE+'gamecenter/'+str(f['id'])+'/landing'),missing))
  for resp in extra:official+=official_rows(resp,'landing',day)
  responses+=extra
 result=decide(cached,official,external,now())
 result['requests']=[{k:v for k,v in r.items() if k!='payload'} for r in responses]
 result['mode']=mode;return result
def synthetic():
 t=now();start=(t+datetime.timedelta(hours=1)).isoformat()
 f={'id':123,'home':'TOR','away':'FLA','start':start}
 r=dict(f,raw_state='FUT');e=dict(f,provider_id='abc',phase='pre',completed=False)
 assert decide([f],[r],[e],t)['fixtures'][0]['state']=='FRESH_OFFICIAL_PREGAME'
 assert decide([f],[],[e],t)['fixtures'][0]['freeze_gate']=='NOT_PROVEN'
 assert decide([f],[r,dict(r,raw_state='LIVE')],[e],t)['fixtures'][0]['state']=='CONFLICT_RECHECK'
 assert decide([f],[r],[dict(e,phase='in')],t)['fixtures'][0]['state']=='CONFLICT_RECHECK'
 assert decide([f],[r],[],t+datetime.timedelta(hours=2))['fixtures'][0]['state']=='LOCKED_TIME'
 assert decide([f],[dict(r,start=(t+datetime.timedelta(hours=2)).isoformat())],[],t)['fixtures'][0]['state']=='CONFLICT_RECHECK'
if __name__=='__main__':
 synthetic()
 root=Path(sys.argv[1]);idx=json.loads((root/'data/index.json').read_text());p=verify(root,idx['latest_test'])
 dates={dt(g['start']).astimezone(KST).date() for g in p['fixtures']};assert len(dates)==1
 day=dates.pop();cached=p['fixtures']
 reports=[]
 for mode in ('normal','primary_down','official_down'):
  r=route(day,cached,mode);reports.append(r)
  print('RC4_SOURCE_FALLBACK '+json.dumps({'mode':mode,'states':dict(__import__('collections').Counter(v['state'] for v in r['fixtures'])),'request_states':dict(__import__('collections').Counter(v['state'] for v in r['requests'])),'unlisted_official_ids':r['unlisted_official_ids'],'unmatched_external_count':len(r['unmatched_external'])}))
 Path('source-fallback-test.json').write_text(json.dumps({'state':'TEST_ONLY','target_date_kst':str(day),'snapshot':idx['latest_test'],'synthetic':'PASS','reports':reports,'limitations':['ESPN is external schedule corroboration, not independent raw NHL state','landing and score are alternate endpoints from the same NHL provider','official-down external status cannot prove official freeze','no live injury/goalie/xG replacement implemented by this test']}))
 assert all(len(r['fixtures'])==len(cached) for r in reports)
 assert all(x['freeze_gate']=='NOT_PROVEN' for x in reports[2]['fixtures'])
