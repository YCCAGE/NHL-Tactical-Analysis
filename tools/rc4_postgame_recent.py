import json,datetime,hashlib,collections,concurrent.futures
from pathlib import Path
from zoneinfo import ZoneInfo
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
now=datetime.datetime.now(datetime.timezone.utc)
kst=ZoneInfo('Asia/Seoul')
today=now.astimezone(kst).date()
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def api(url):
 raw=get(url);return json.loads(raw),hashlib.sha256(raw).hexdigest()
base='https://api-web.nhle.com/v1/'
fixtures={}
for day in (today-datetime.timedelta(days=2),today-datetime.timedelta(days=1),today):
 data,_=api(base+'schedule/'+str(day))
 for d in data['gameWeek']:
  for g in d['games']:
   if g['gameType']==2 and g['gameState'] in ('OFF','FINAL') and today-datetime.timedelta(days=2)<=dt(g['startTimeUTC']).astimezone(kst).date()<=today and dt(g['startTimeUTC'])<now:
    fixtures[g['id']]=g
def collect(g):
 i=g['id'];r={'id':i,'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC']}
 try:
  b,bhash=api(base+f'gamecenter/{i}/boxscore');p,phash=api(base+f'gamecenter/{i}/play-by-play')
  assert b['id']==p['id']==i and b['gameState'] in ('OFF','FINAL')
  h,a=b['homeTeam']['id'],b['awayTeam']['id']
  assert p['homeTeam']['id']==h and p['awayTeam']['id']==a
  goals=collections.Counter();sog=collections.Counter();ev_goals=collections.Counter()
  all_goals=collections.Counter()
  for e in p['plays']:
   period=e.get('periodDescriptor',{}).get('number',99);kind=e.get('typeDescKey');team=e.get('details',{}).get('eventOwnerTeamId')
   if kind=='goal' and period<=4 and e.get('periodDescriptor',{}).get('periodType')!='SO':
    assert team in (h,a);all_goals[team]+=1
   if period not in (1,2,3):continue
   if kind=='goal':assert team in (h,a);goals[team]+=1
   if e.get('situationCode')=='1551' and kind in ('goal','shot-on-goal'):
    assert team in (h,a);sog[team]+=1
    if kind=='goal':ev_goals[team]+=1
  final=(b['homeTeam']['score'],b['awayTeam']['score'])
  reg=(goals[h],goals[a]);all_score=(all_goals[h],all_goals[a])
  last_type=b.get('gameOutcome',{}).get('lastPeriodType') or p.get('gameOutcome',{}).get('lastPeriodType')
  if last_type=='SO':
   assert reg[0]==reg[1] and all_score==reg and abs(final[0]-final[1])==1 and min(final)==reg[0]
  else:assert final==all_score and (reg[0]==reg[1] or final==reg)
  players={}
  for side in ('homeTeam','awayTeam'):
   groups=b['playerByGameStats'][side]
   players[side]={'goalies':[{'id':v['playerId'],'name':v.get('name',{}).get('default'),'starter':v.get('starter'),'saves':v.get('saves'),'shots':v.get('shotsAgainst'),'ga':v.get('goalsAgainst'),'toi':v.get('toi')} for v in groups['goalies']],'skaters':[{'id':v['playerId'],'name':v.get('name',{}).get('default'),'toi':v.get('toi'),'position':v.get('position')} for group in ('forwards','defense') for v in groups[group]]}
  r.update({'state':'OFFICIAL_REGULATION_RECONCILED','official_state':b['gameState'],'reg_home':reg[0],'reg_away':reg[1],'direction':'HOME' if reg[0]>reg[1] else 'AWAY' if reg[1]>reg[0] else 'DRAW','final_home':final[0],'final_away':final[1],'last_period_type':last_type,'reg_5v5_sog':{'home':sog[h],'away':sog[a]},'reg_5v5_goals':{'home':ev_goals[h],'away':ev_goals[a]},'actual_players':players,'source_hashes':{'boxscore':bhash,'play_by_play':phash},'sources':[base+f'gamecenter/{i}/boxscore',base+f'gamecenter/{i}/play-by-play'],'scope':'official factual results; game TOI not shared TOI; no xG inference or prediction comparison'})
 except Exception as e:r.update({'state':'RETRY_REQUIRED','reason':str(e)[:300] or type(e).__name__})
 return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(collect,fixtures.values()))
Path('postgame-recent.json').write_text(json.dumps({'observed_at':now.isoformat(),'games':out}))
print('RC4_POSTGAME_RECENT '+json.dumps({'games':len(out),'results':[{k:v for k,v in g.items() if k not in ('actual_players','source_hashes','sources')} for g in out]}))
