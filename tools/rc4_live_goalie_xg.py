import json,csv,io,zipfile,collections,math,concurrent.futures,datetime
from pathlib import Path
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
context=json.loads(Path('live-context.json').read_text())
manifest=json.loads(Path('live-manifest.json').read_text())
wanted={}
for team,v in context['teams'].items():
 for pid,starts in v['goalie_actual_last3_within_team_last10'].items():
  for s in starts:wanted[(s['game'],int(pid))]=dict(s,team=team,goalie_id=int(pid))
lookup={str(i)[-5:]:i for i,p in wanted};lookup.update({str(i):i for i,p in wanted})
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
digest=hashlib.sha256(b).hexdigest()
mp=collections.defaultdict(list)
bad=collections.Counter()
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'));assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  reader=csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
  fields=set(reader.fieldnames or [])
  required={'game_id','goalieIdForShot','period','time','xGoal','goal','shotWasOnGoal','shotOnEmptyNet'}
  assert required<=fields,sorted(required-fields)
  shooter_col='shooterPlayerId' if 'shooterPlayerId' in fields else None
  for r in reader:
   i=lookup.get(r['game_id'])
   if i is None:continue
   try:
    pid=int(float(r['goalieIdForShot']));period=int(r['period'])
    if (i,pid) not in wanted or period>4 or float(r['shotOnEmptyNet']):continue
    x=float(r['xGoal']);assert math.isfinite(x) and 0<=x<=1
    goal=int(float(r['goal']));sog=int(float(r['shotWasOnGoal']));assert goal in (0,1) and sog in (0,1)
    t=float(r['time'])-(period-1)*1200
    assert t.is_integer()
    shooter=int(float(r[shooter_col])) if shooter_col and r[shooter_col] else None
    mp[(i,pid)].append({'period':period,'time':int(t),'shooter':shooter,'kind':'goal' if goal else 'shot-on-goal' if sog else 'missed-shot','xg':x,'goal':goal,'sog':sog})
   except (ValueError,TypeError,AssertionError,KeyError,OverflowError):
    bad[i]+=1
def fetch(i):
 try:
  p=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/play-by-play'));assert p['id']==i
  return i,p,None
 except Exception as e:return i,None,str(e)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
 official={i:(p,e) for i,p,e in pool.map(fetch,sorted({i for i,p in wanted}))}
def event_key(e):return (e['period'],e['time'],e['shooter'],e['kind'])
out=[]
for (i,pid),s in wanted.items():
 rows=mp[(i,pid)];pbp,err=official[i];ev=[]
 if pbp:
  for e in pbp['plays']:
   period=e.get('periodDescriptor',{}).get('number',99);kind=e.get('typeDescKey')
   if period not in (1,2,3,4) or kind not in ('goal','shot-on-goal','missed-shot'):continue
   d=e.get('details',{})
   if d.get('goalieInNetId')!=pid:continue
   ev.append({'period':period,'time':sec(e['timeInPeriod']),'shooter':d.get('scoringPlayerId') if kind=='goal' else d.get('shootingPlayerId'),'kind':kind})
 a=collections.Counter(event_key(r) for r in rows)
 o=collections.Counter(event_key(r) for r in ev)
 # A duplicate key is ambiguous, never claim an exact match.
 unique={k for k,v in a.items() if v==1 and o[k]==1 and k[2] is not None}
 linked=[r for r in rows if event_key(r) in unique]
 source_goals=sum(r['goal'] for r in rows);source_shots=sum(r['sog'] for r in rows)
 pbp_goals=sum(r['kind']=='goal' for r in ev);pbp_shots=sum(r['kind'] in ('goal','shot-on-goal') for r in ev)
 box_mp=bool(rows) and (source_goals,source_shots)==(s['ga'],s['shots'])
 box_pbp=pbp is not None and (pbp_goals,pbp_shots)==(s['ga'],s['shots'])
 exact=bool(rows) and len(linked)==len(rows)==len(ev) and box_mp and box_pbp and not bad[i]
 state='EVENT_RECONCILED_SOURCE_GSAX' if exact else 'COUNT_MATCH_EVENT_INCOMPLETE' if box_mp and box_pbp else 'RETRY_REQUIRED' if not rows or not pbp else 'CONFLICT'
 xg=sum(r['xg'] for r in rows)
 out.append(dict(s,state=state,mp_shots=source_shots,mp_goals=source_goals,pbp_shots=pbp_shots if pbp else None,pbp_goals=pbp_goals if pbp else None,mp_attempts=len(rows),pbp_attempts=len(ev),matched_attempts=len(linked),invalid_source_rows_in_game=bad[i],source_xga=xg if exact else None,source_gsax=xg-s['ga'] if exact else None,linked_attempt_xg_partial=sum(r['xg'] for r in linked) if linked else None,source_error=err))
report={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'fixtures':context['fixtures'],'source':'MoneyPuck shot model and NHL official box/PBP','source_hash':digest,'shooter_field':shooter_col,'rows':out,'scope':'all strengths including OT, excluding shootout; source-model GSAx only when counts and exact event keys agree, not independent xG model validation; missed shot goalie identity may be absent; recent starts within team last10'}
Path('live-goalie-xg.json').write_text(json.dumps(report))
print('RC4_LIVE_GOALIE_XG '+json.dumps({'rows':len(out),'states':dict(collections.Counter(r['state'] for r in out)),'shooter_field':shooter_col,'events_linked':sum(r['matched_attempts'] for r in out),'source_attempts':sum(r['mp_attempts'] for r in out),'sample':out[:3]}))
