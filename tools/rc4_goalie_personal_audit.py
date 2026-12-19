"""Fixed pregame-input goalie audit; no target-game outcomes used.
Reconstruct personal start history, then cross-check NHL and MoneyPuck.
Not a prospective prediction or independent validation of the xG model."""
import json,csv,io,zipfile,collections,math,datetime,concurrent.futures,hashlib,sys
from pathlib import Path
from zoneinfo import ZoneInfo
from rc4_durable_store import verify
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
UTC=datetime.timezone.utc;ET=ZoneInfo('America/New_York')
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def fetch(url):
 b=get(url);return json.loads(b),hashlib.sha256(b).hexdigest(),datetime.datetime.now(UTC).isoformat()
def sec(s):
 a,b=map(int,s.split(':'));return a*60+b
root=Path(sys.argv[1])
entry={'path':'data/snapshots/slates/2026-12-03/e70c278dd89fe768b9e462b476a602d966e125a22ec0f1960818137d558e8f34.json','sha256':'e70c278dd89fe768b9e462b476a602d966e125a22ec0f1960818137d558e8f34','bytes':528290}
p=verify(root,entry) if not __import__('os').environ.get('RC4_CANDIDATE_PACKET') else json.loads(Path(__import__('os').environ['RC4_CANDIDATE_PACKET']).read_text())
live_candidate=bool(__import__('os').environ.get('RC4_CANDIDATE_PACKET'))
if live_candidate:entry={'candidate_packet_sha256':hashlib.sha256(Path(__import__('os').environ['RC4_CANDIDATE_PACKET']).read_bytes()).hexdigest()}
cutoff=dt(p['published_at']);target_ids={g['id'] for g in p['fixtures']}
# Conservative calendar embargo: only games dated before target ET date.
date=min(dt(g['start']).astimezone(ET).date().isoformat() for g in p['fixtures'])
assert cutoff<min(dt(g['start']) for g in p['fixtures'])
players=set();sides=[]
for f in p['fixtures']:
 for team,v in f['teams'].items():
  ids={int(k) for k in v.get('goalie_xg_recent_starts',{})}
  c=v.get('goalie_candidate') or {}
  if c.get('nhl_id'):ids.add(int(c['nhl_id']))
  players.update(ids)
  sides.append({'game_id':f['id'],'team':team,'opponent':f['away'] if team==f['home'] else f['home'],'cached_candidate':c,'ids':sorted(ids),'old_starts':{k:[r['game'] for r in rows] for k,rows in v.get('goalie_xg_recent_starts',{}).items()}})
def log(pid):
 url=f'https://api-web.nhle.com/v1/player/{pid}/game-log/20262027/2'
 try:
  j,h,stamp=fetch(url)
  rows=[r for r in j['gameLog'] if r.get('gameDate','9999')<date and r.get('gameId') not in target_ids]
  rows.sort(key=lambda r:(r['gameDate'],r['gameId']),reverse=True)
  assert len({r['gameId'] for r in rows})==len(rows)
  # Fetch up to 12 appearances, including relief, to establish true last three starts.
  # A missing newer box blocks claiming a complete ordered window.
  return pid,{'rows':rows[:12],'appearance_count':len(rows),'source':url,'hash':h,'observed_at':stamp}
 except Exception as e:return pid,{'rows':[],'source':url,'error':str(e)[:200]}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:logs=dict(pool.map(log,sorted(players)))
ids={r['gameId'] for l in logs.values() for r in l['rows']}
assert not ids&target_ids
def box(i):
 url=f'https://api-web.nhle.com/v1/gamecenter/{i}/boxscore'
 try:
  j,h,stamp=fetch(url);assert j['id']==i and j['gameState'] in ('OFF','FINAL')
  assert dt(j['startTimeUTC']).astimezone(ET).date().isoformat()<date
  assert dt(j['startTimeUTC'])<cutoff
  return i,{'data':j,'source':url,'hash':h,'observed_at':stamp}
 except Exception as e:return i,{'error':str(e)[:200],'source':url}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:boxes=dict(pool.map(box,sorted(ids)))
hist={};wanted={}
for pid,l in logs.items():
 starts=[];unknown=[];relief=[];count_conflicts=[]
 for r in l['rows']:
  i=r['gameId'];b=boxes[i];j=b.get('data')
  if not j:unknown.append(i);continue
  matches=[(side,v) for side in ('homeTeam','awayTeam') for v in j['playerByGameStats'][side]['goalies'] if v['playerId']==pid]
  if len(matches)!=1:unknown.append(i);continue
  side,v=matches[0]
  if v.get('starter') is False:relief.append(i);continue
  if v.get('starter') is not True:unknown.append(i);continue
  try:
   sa=int(v['shotsAgainst']);ga=int(v['goalsAgainst']);sv=int(v['saves']);toi=sec(v['toi'])
   assert sa==sv+ga and 0<=ga<=sa and toi>0
   fields={'shotsAgainst':sa,'goalsAgainst':ga,'saves':sv}
   mismatches={k:[r[k],val] for k,val in fields.items() if r.get(k) is not None and r[k]!=val}
   if r.get('toi') and sec(r['toi'])!=toi:mismatches['toi']=[r['toi'],v['toi']]
   if r.get('gamesStarted') is not None and r['gamesStarted']!=1:mismatches['gamesStarted']=[r['gamesStarted'],1]
   if mismatches:count_conflicts.append(i)
   row={'game':i,'goalie_id':pid,'team':j[side]['abbrev'],'opponent':j['awayTeam' if side=='homeTeam' else 'homeTeam']['abbrev'],'date':r['gameDate'],'start':j['startTimeUTC'],'name':v['name']['default'],'shots':sa,'ga':ga,'saves':sv,'toi_seconds':toi,'box_source':b['source'],'box_hash':b['hash'],'box_observed_at':b['observed_at'],'log_conflicts':mismatches}
   starts.append(row);wanted[(i,pid)]=row
  except Exception as e:unknown.append(i);continue
  if len(starts)==3:break
 hist[pid]={'starts':starts,'unknown_newer_appearances':unknown,'relief_excluded':relief,'log_count_conflicts':count_conflicts,'log':{k:v for k,v in l.items() if k!='rows'},'window_state':'LAST3_STARTS_VERIFIED' if len(starts)==3 and not unknown else 'PARTIAL_START_WINDOW'}
# Use same model and shot definition for recent opponent profiles.
opponent_games={}
for f in p['fixtures']:
 for team,v in f['teams'].items():
  opponent_games[team]=v['requested_game_ids']
assert not set(i for v in opponent_games.values() for i in v)&target_ids
lookup={str(i)[-5:]:i for i in ({i for i,pid in wanted}|{i for v in opponent_games.values() for i in v})}
lookup.update({str(i):i for i in list(lookup.values())})
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000);shot_hash=hashlib.sha256(b).hexdigest()
mp=collections.defaultdict(list);bad=collections.Counter();attack=collections.defaultdict(list)
def bucket(x):return 'under_0.05' if x<.05 else '0.05_to_0.15' if x<.15 else '0.15_plus'
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'));assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
   i=lookup.get(r['game_id'])
   if i is None:continue
   try:
    period=int(r['period'])
    if period>4 or float(r['shotOnEmptyNet']):continue
    x=float(r['xGoal']);assert math.isfinite(x) and 0<=x<=1
    five=period<=3 and float(r['homeSkatersOnIce'])==5 and float(r['awaySkatersOnIce'])==5 and not float(r['homeEmptyNet']) and not float(r['awayEmptyNet'])
    team=r['teamCode']
    if five and i in opponent_games.get(team,[]):attack[(team,i)].append(x)
    pid=int(float(r['goalieIdForShot']))
    if (i,pid) not in wanted:continue
    t=float(r['time'])-(period-1)*1200
    assert t.is_integer()
    goal=int(float(r['goal']));sog=int(float(r['shotWasOnGoal']))
    assert goal in (0,1) and sog in (0,1)
    shooter=int(float(r['shooterPlayerId']))
    mp[(i,pid)].append({'key':(period,int(t),shooter,'goal' if goal else 'shot-on-goal' if sog else 'missed-shot'),'xg':x,'goal':goal,'sog':sog,'five':five})
   except (ValueError,KeyError,TypeError,OverflowError,AssertionError):bad[i]+=1
def pbp(i):
 url=f'https://api-web.nhle.com/v1/gamecenter/{i}/play-by-play'
 try:
  j,h,stamp=fetch(url);assert j['id']==i
  return i,{'data':j,'source':url,'hash':h,'observed_at':stamp}
 except Exception as e:return i,{'source':url,'error':str(e)[:200]}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:events=dict(pool.map(pbp,sorted({i for i,pid in wanted})))
def distribution(xs):
 return {'attempts':len(xs),'xg':sum(xs),'xg_per_attempt':sum(xs)/len(xs) if xs else None,'bins':dict(collections.Counter(bucket(x) for x in xs))}
for (i,pid),row in wanted.items():
 source=mp[(i,pid)];e=events[i];ev=[]
 for v in e.get('data',{}).get('plays',[]):
  period=v.get('periodDescriptor',{}).get('number');kind=v.get('typeDescKey');d=v.get('details',{})
  if period not in (1,2,3,4) or kind not in ('goal','shot-on-goal','missed-shot') or d.get('goalieInNetId')!=pid:continue
  ev.append((period,sec(v['timeInPeriod']),d.get('scoringPlayerId') if kind=='goal' else d.get('shootingPlayerId'),kind))
 a=collections.Counter(r['key'] for r in source);o=collections.Counter(ev)
 linked=[r for r in source if a[r['key']]==1 and o[r['key']]==1 and r['key'][2] is not None]
 pbp_sa=sum(k[3] in ('goal','shot-on-goal') for k in ev);pbp_ga=sum(k[3]=='goal' for k in ev)
 official_match='data' in e and (pbp_sa,pbp_ga)==(row['shots'],row['ga'])
 mp_match=bool(source) and (sum(r['sog'] for r in source),sum(r['goal'] for r in source))==(row['shots'],row['ga'])
 exact=official_match and mp_match and len(linked)==len(source)==len(ev) and not bad[i] and not row['log_conflicts']
 row.update({'pbp_source':e['source'],'pbp_hash':e.get('hash'),'pbp_observed_at':e.get('observed_at'),'official_pbp_counts_match':official_match,'source_counts_match':mp_match,'event_linked':len(linked),'source_attempts':len(source),'pbp_attempts':len(ev),'state':'EVENT_RECONCILED_SOURCE_GSAX' if exact else 'PARTIAL_OR_CONFLICT','source_gsax':sum(r['xg'] for r in source)-row['ga'] if exact else None,'source_xga':sum(r['xg'] for r in source) if exact else None,'linked_5v5_shot_quality':distribution([r['xg'] for r in linked if r['five']])})
for pid,h in hist.items():
 rows=h['starts'];exact=[r for r in rows if r['source_gsax'] is not None]
 toi=sum(r['toi_seconds'] for r in rows);shots=sum(r['shots'] for r in rows);sv=sum(r['saves'] for r in rows)
 full=h['window_state']=='LAST3_STARTS_VERIFIED' and len(exact)==3
 h['summary']={'n':len(rows),'official_pbp_counts_verified':sum(r['official_pbp_counts_match'] and not r['log_conflicts'] for r in rows),'shots':shots,'saves':sv,'sv_pct':sv/shots if shots else None,'toi_seconds':toi,'gsax_exact_n':len(exact),'last3_gsax':sum(r['source_gsax'] for r in exact) if full else None,'last3_gsax60':3600*sum(r['source_gsax'] for r in exact)/toi if full and toi else None,'verified_subset_gsax':sum(r['source_gsax'] for r in exact) if exact else None,'verified_subset_game_ids':[r['game'] for r in exact]}
for s in sides:
 t=s['opponent'];xs=[x for i in opponent_games.get(t,[]) for x in attack[(t,i)]]
 s['opponent_5v5_model_shot_profile']=dict(distribution(xs),game_ids=[i for i in opponent_games.get(t,[]) if attack[(t,i)]],requested_ids=opponent_games.get(t,[]))
 s['changed_start_windows']=[pid for pid in s['ids'] if set(s['old_starts'].get(str(pid),[]))!={r['game'] for r in hist[pid]['starts']}]
 assert all(r['game'] not in target_ids and r['date']<date for pid in s['ids'] for r in hist[pid]['starts'])
report={'state':'CANDIDATE_LIVE_INPUT_TEST_ONLY' if live_candidate else 'HISTORICAL_INPUT_TEST_ONLY','snapshot':entry,'cutoff':cutoff.isoformat(),'date_embargo':date,'shot_source_sha256':shot_hash,'sides':sides,'players':hist,'limitations':['later retrieval of historical games, not evidence of pregame publication availability','snapshot candidate pool only, not all morning lineup revisions','xG bins are descriptive model probabilities, not observed shot types or calibrated predictive weights','linked five-on-five exposure partial; do not compare as complete','no independent xG model validation','no automatic direction change']}
Path('goalie-personal-audit.json').write_text(json.dumps(report))
print('RC4_GOALIE_PERSONAL_AUDIT '+json.dumps({'sides':len(sides),'players':len(hist),'log_success':sum('error' not in v['log'] for v in hist.values()),'last3_windows':sum(v['window_state']=='LAST3_STARTS_VERIFIED' for v in hist.values()),'starts':len(wanted),'official_count_matches':sum(v['official_pbp_counts_match'] and not v['log_conflicts'] for v in wanted.values()),'full_gsax_windows':sum(v['summary']['last3_gsax'] is not None for v in hist.values()),'exact_gsax_starts':sum(v['source_gsax'] is not None for v in wanted.values()),'changed_windows':len({pid for s in sides for pid in s['changed_start_windows']}),'opponent_profiles':sum(s['opponent_5v5_model_shot_profile']['attempts']>0 for s in sides),'target_outcomes_used':False}))
assert len(sides)==2*len(p['fixtures']) and wanted
assert all((v['summary']['last3_gsax'] is None) or v['summary']['gsax_exact_n']==3 for v in hist.values())
