import json,csv,io,zipfile,collections,math
from pathlib import Path
# Reuse verified download and shift reconstruction helpers without executing their report.
src=Path('tools/rc4_units.py').read_text().split('games=json.loads')[0]
exec(src)
import os
live=os.environ.get('RC4_LIVE')=='1'
matchups=os.environ.get('RC4_MATCHUPS')=='1'
clock_check=os.environ.get('RC4_CLOCK_CHECK')=='1'
cache_path=Path('live-unit-cache.json')
cache={}
if live:
 manifest=json.loads(Path('live-manifest.json').read_text())
 fixtures=manifest['fixtures'];history={int(k):v for k,v in manifest['history'].items()}
 if cache_path.exists():
  old=json.loads(cache_path.read_text())
  assert old['schema']==1
  cache={int(k):v for k,v in old['games'].items()}
else:
 exec(Path('tools/rc4_historical_cutoff.py').read_text().split('b=get(')[0])
wanted=set()
for team in sorted({g[k] for g in fixtures for k in ('home','away')}):
 seq=sorted((i for i,g in history.items() if team in (g['home'],g['away'])),key=lambda i:history[i]['start'])
 wanted.update(seq[-5:])
if matchups:
 for fixture in fixtures:
  wanted.update(i for i,g in history.items() if {g['home'],g['away']}=={fixture['home'],fixture['away']})
reused={i:cache[i] for i in wanted if i in cache and cache[i].get('status')=='DERIVED' and (not matchups or 'matchups' in cache[i]) and (not clock_check or cache[i].get('clock_verification_version')==1)}
games=[dict(history[i],id=i) for i in sorted(wanted-set(reused))]
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
shot_hash=hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'))
 assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  rows=collections.defaultdict(list)
  keys={str(g['id'])[-5:] for g in games}
  for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
   if r['game_id'][-5:] in keys:rows[r['game_id'][-5:]].append(r)
out=list(reused.values())
for g in games:
 gid=g['id']
 if not rows.get(str(gid)[-5:]):
  out.append({'id':gid,'status':'RETRY_REQUIRED','reason':'no source shot rows'});continue
 try:
  box=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore'));shifts=json.loads(get(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}'))['data']
  if not shifts:
   import time
   for delay in (2,5):
    time.sleep(delay)
    shifts=json.loads(get(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}'))['data']
    if shifts:break
  if not shifts:
   out.append({'id':gid,'status':'RETRY_REQUIRED','reason':'empty official shifts'});continue
  teams=[box[s]['id'] for s in ('homeTeam','awayTeam')];pos={}
  official_events=collections.defaultdict(list)
  pbp_hash=None;clock_error=None
  if clock_check:
   try:
    raw_pbp=get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play')
    pbp=json.loads(raw_pbp);assert pbp['id']==gid
    pbp_hash=hashlib.sha256(raw_pbp).hexdigest()
    for e in pbp['plays']:
     period=e.get('periodDescriptor',{}).get('number')
     kind=e.get('typeDescKey');d=e.get('details',{})
     if period not in (1,2,3) or kind not in ('goal','shot-on-goal','missed-shot') or e.get('situationCode')!='1551':continue
     shooter=d.get('scoringPlayerId') if kind=='goal' else d.get('shootingPlayerId')
     goalie=d.get('goalieInNetId');team=d.get('eventOwnerTeamId')
     if not shooter or not goalie or team not in teams:continue
     official_events[(period,sec(e['timeInPeriod']),shooter,goalie,team,kind)].append(e.get('eventId'))
   except Exception as exc:clock_error=str(exc)[:200] or type(exc).__name__
  clock=collections.Counter();verified_xg=[0.,0.];source_keys=collections.Counter()
  def shot_key(r,side):
   try:
    period=int(r['period']);t=float(r['time'])-(period-1)*1200
    if not t.is_integer():return None
    return (period,int(t),int(float(r['shooterPlayerId'])),int(float(r['goalieIdForShot'])),teams[side],'goal' if float(r['goal']) else 'shot-on-goal' if float(r['shotWasOnGoal']) else 'missed-shot')
   except (ValueError,TypeError,KeyError,OverflowError):return None
  if clock_check:
   for r in rows[str(gid)[-5:]]:
    if r['game_id'] not in (str(gid),str(gid)[-5:]):continue
    if int(r['period'])>3 or float(r['homeSkatersOnIce'])!=5 or float(r['awaySkatersOnIce'])!=5 or float(r['homeEmptyNet'])!=0 or float(r['awayEmptyNet'])!=0:continue
    side=0 if r['teamCode']==g['home'] else 1 if r['teamCode']==g['away'] else None
    if side is not None:source_keys[shot_key(r,side)]+=1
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
  matchup_toi=collections.Counter();matchup_xg=collections.defaultdict(lambda:[0.,0.])
  def pairs(u):
   return [(hk,hi,ak,ai) for hk,hi in zip(('F','D'),u[0]) for ak,ai in zip(('F','D'),u[1])]
  for period in (1,2,3):
   for t in range(1200):
    u=units(period,t)
    if u:
     for team,(fw,df) in zip(teams,u):
      for kind,ids in [('F',fw),('D',df)]:toi[(team,kind,ids)]+=1
     if matchups:matchup_toi.update(pairs(u))
  total=[0.,0.];matched=[0.,0.];eligible=linked=0;ambiguous=0
  for r in rows[str(gid)[-5:]]:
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
   if clock_check:
    k=shot_key(r,side)
    if k is None or source_keys[k]!=1 or len(official_events.get(k,[]))!=1:
     clock['event_unmatched']+=1;continue
    # Cross-check observed shooter and goalie against reconstructed official shifts on both sides of the event.
    if k[2] not in ice[(teams[side],k[0],t)] or k[2] not in ice[(teams[side],k[0],t-1)] or k[3] not in ice[(teams[1-side],k[0],t)] or k[3] not in ice[(teams[1-side],k[0],t-1)]:
     clock['shift_identity_conflict']+=1;continue
    clock['verified']+=1;verified_xg[side]+=x
   linked+=1;matched[side]+=x
   if matchups:
    for k in pairs(u):matchup_xg[k][side]+=x
   for i,(fw,df) in enumerate(u):
    for kind,ids in [('F',fw),('D',df)]:
     m=metrics[(teams[i],kind,ids)];idx=0 if i==side else 1;m[idx]+=x;m[idx+2]+=1
  for i,team in enumerate(teams):
   for kind in ('F','D'):
    assert abs(sum(v[0] for k,v in metrics.items() if k[:2]==(team,kind))-matched[i])<1e-7
    assert abs(sum(v[1] for k,v in metrics.items() if k[:2]==(team,kind))-matched[1-i])<1e-7
  if matchups:
   for hk in ('F','D'):
    for ak in ('F','D'):
     for side in (0,1):
      assert abs(sum(v[side] for k,v in matchup_xg.items() if k[0]==hk and k[2]==ak)-matched[side])<1e-7
     assert sum(v for k,v in matchup_toi.items() if k[0]==hk and k[2]==ak)==sum(v for k,v in toi.items() if k[0]==teams[0] and k[1]==hk)
  out.append({'id':gid,'status':'DERIVED','units':[{'team':k[0],'team_abbrev':g['home'] if k[0]==teams[0] else g['away'],'kind':k[1],'players':k[2],'toi_seconds':v,'xgf':round(metrics[k][0],5),'xga':round(metrics[k][1],5)} for k,v in toi.items()],'eligible':eligible,'linked':linked,'ambiguous':ambiguous,'conservation':'PASS','units_with_events':len(metrics),'toi_units':len(toi),'clock_assumption':'cumulative game seconds; requires independent event match','xg_coverage':[round(matched[i]/total[i],4) if total[i] else None for i in range(2)]})
  if clock_check:
   assert linked==clock['verified']
   assert eligible==linked+ambiguous+clock['event_unmatched']+clock['shift_identity_conflict']
   out[-1].update({'clock_verification_version':1,'clock_verification':'PARTIAL_EVENT_IDENTITY_RECONCILED' if linked else 'NO_VERIFIED_EVENT','official_pbp_sha256':pbp_hash,'clock_counts':dict(clock),'clock_error':clock_error,'clock_assumption':'event second, shooter and goalie reconciled to official PBP and adjacent shift seconds; full skater identity and continuous strength not independently established'})
  if matchups:
   out[-1].update({'home':g['home'],'away':g['away'],'matchup_conservation':'PASS','matchups':[{'home_kind':k[0],'home_players':k[1],'away_kind':k[2],'away_players':k[3],'toi_seconds':v,'home_xg':round(matchup_xg[k][0],5),'away_xg':round(matchup_xg[k][1],5)} for k,v in matchup_toi.items()]})
 except Exception as e:
  out.append({'id':gid,'status':'RETRY_REQUIRED','reason':str(e)[:300]})
if live:
 for g in out:
  if g['id'] not in reused:
   import datetime
   g['observed_at']=datetime.datetime.now(datetime.timezone.utc).isoformat();g['shot_source_sha256']=shot_hash
  previous=cache.get(g['id'])
  if previous and previous.get('status')=='DERIVED' and g.get('status')!='DERIVED':continue
  cache[g['id']]=g
 tmp=cache_path.with_suffix('.tmp')
 tmp.write_text(json.dumps({'schema':1,'games':cache}))
 tmp.replace(cache_path)
 print('RC4_INCREMENTAL '+json.dumps({'wanted':len(wanted),'reused':len(reused),'attempted':len(games),'cache_records':len(cache),'retry_required':sum(g['status']!='DERIVED' for g in out)}))
report={'games':out,'source':'MoneyPuck.com and NHL','scope':'coverage and conservation test only; no raw xG redistribution'}
Path('historical-unit-metrics.json').write_text(json.dumps(report))
print('RC4_HIST_METRICS '+json.dumps({'games':[{k:v for k,v in g.items() if k not in ('units','matchups')} for g in out],'unit_rows':sum(len(g.get('units',[])) for g in out),'matchup_rows':sum(len(g.get('matchups',[])) for g in out)}))
assert live or any(g.get('linked',0)>0 for g in out)
