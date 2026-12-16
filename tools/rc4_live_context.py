import json,csv,io,zipfile,collections,math,datetime,concurrent.futures
from pathlib import Path
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
m=json.loads(Path('live-manifest.json').read_text())
history={int(k):v for k,v in m['history'].items()}
teams=sorted(m['wanted'])
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
seqs={t:sorted((i for i,g in history.items() if t in (g['home'],g['away'])),key=lambda i:history[i]['start']) for t in teams}
lookup={str(i)[-5:]:i for i in history};lookup.update({str(i):i for i in history})
x=collections.defaultdict(lambda:[0.,0.]);errors={}
try:
 b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  n=next(n for n in z.namelist() if n.endswith('.csv'));assert z.getinfo(n).file_size<=250000000
  with z.open(n) as f:
   for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
    i=lookup.get(r['game_id'])
    if i is None or int(r['period'])>3 or float(r['homeSkatersOnIce'])!=5 or float(r['awaySkatersOnIce'])!=5 or float(r['homeEmptyNet']) or float(r['awayEmptyNet']):continue
    g=history[i];assert r['teamCode'] in (g['home'],g['away'])
    v=float(r['xGoal']);assert math.isfinite(v) and 0<=v<=1
    x[i][0 if r['teamCode']==g['home'] else 1]+=v
except Exception as e:
 errors['team_xg']=str(e);x.clear()
# Use only earlier UTC calendar days for opponent baselines to avoid same-day future leakage.
prior=collections.defaultdict(lambda:[0.,0.,0]);records=collections.defaultdict(list)
ordered=sorted(x,key=lambda i:history[i]['start'])
from itertools import groupby
for day,group in groupby(ordered,key=lambda i:history[i]['start'][:10]):
 ids=list(group)
 for i in ids:
  g=history[i];h,a=g['home'],g['away'];hf,af=x[i]
  for t,o,f,ag,venue in [(h,a,hf,af,'home'),(a,h,af,hf,'away')]:
   p=prior[o];opp=100*p[0]/(p[0]+p[1]) if p[2]>=5 and p[0]+p[1]>0 else None
   records[t].append({'game':i,'opponent':o,'venue':venue,'xgf':f,'xga':ag,'opponent_prior_pct':opp,'opponent_prior_n':p[2],'start':g['start'],'residual_pp':100*f/(f+ag)-(100-opp) if opp is not None and f+ag else None})
 for i in ids:
  g=history[i];hf,af=x[i]
  for t,f,ag in [(g['home'],hf,af),(g['away'],af,hf)]:
   p=prior[t];p[0]+=f;p[1]+=ag;p[2]+=1
def summarize(seq):
 f=sum(r['xgf'] for r in seq);a=sum(r['xga'] for r in seq);v=[r['residual_pp'] for r in seq if r['residual_pp'] is not None]
 return {'n':len(seq),'xgf':f,'xga':a,'xgf_pct':100*f/(f+a) if f+a else None,'opponent_residual_pp':sum(v)/len(v) if v else None,'adjustment_n':len(v)}
def fetch(i):
 result={}
 for key,endpoint in [('box','boxscore'),('pbp','play-by-play')]:
  try:result[key]=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/{endpoint}'))
  except Exception as e:result[key+'_error']=str(e)
 if 'box' in result and not all('powerPlayConversion' in result['box'].get(s,{}) for s in ('homeTeam','awayTeam')):
  try:result['rail']=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/right-rail'))
  except Exception as e:result['rail_error']=str(e)
 return i,result
wanted=sorted({i for t in teams for i in seqs[t][-10:]})
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:data=dict(pool.map(fetch,wanted))
def parse(s):
 a,b=map(int,s.split('/'));assert 0<=a<=b;return a,b
out={}
for t in teams:
 seq=seqs[t];rows=records[t];recent=seq[-10:];starts=collections.defaultdict(list);reg=[];pp=[0,0];against=[0,0];missing={'box':[],'regulation':[],'special':[]}
 for i in recent:
  g=history[i];side='homeTeam' if g['home']==t else 'awayTeam';other='awayTeam' if side=='homeTeam' else 'homeTeam';d=data[i];b=d.get('box');p=d.get('pbp')
  try:
   for v in b['playerByGameStats'][side]['goalies']:
    if v.get('starter') is True:starts[str(v['playerId'])].append({'game':i,'name':v['name']['default'],'saves':v.get('saves'),'shots':v.get('shotsAgainst'),'ga':v.get('goalsAgainst')})
  except Exception:missing['box'].append(i)
  try:
   goals=collections.Counter(e.get('details',{}).get('eventOwnerTeamId') for e in p['plays'] if e.get('typeDescKey')=='goal' and e.get('periodDescriptor',{}).get('number',99)<=3)
   reg.append({'game':i,'gf':goals[p[side]['id']],'ga':goals[p[other]['id']],'venue':side})
  except Exception:missing['regulation'].append(i)
  try:
   if b and all('powerPlayConversion' in b[s] for s in ('homeTeam','awayTeam')):
    own,opp=parse(b[side]['powerPlayConversion']),parse(b[other]['powerPlayConversion'])
   else:
    rail=d['rail'];r=next(r for r in rail.get('teamGameStats',rail.get('summary',{}).get('teamGameStats',[])) if r['category'] in ('powerPlay','powerPlayGoals'))
    own,opp=(parse(r['homeValue']),parse(r['awayValue'])) if side=='homeTeam' else (parse(r['awayValue']),parse(r['homeValue']))
   for k in (0,1):pp[k]+=own[k];against[k]+=opp[k]
  except Exception:missing['special'].append(i)
 target=next(g for g in m['fixtures'] if t in (g['home'],g['away']))
 opponent=target['away'] if t==target['home'] else target['home']
 matchup_rows=[r for r in rows if r['opponent']==opponent]
 out[t]={'recent_game_five_on_five':[r for r in rows if r['game'] in recent],'current_opponent_season_h2h':{'opponent':opponent,'summary':summarize(matchup_rows),'games':matchup_rows,'missing_game_ids':[i for i in seq if opponent in (history[i]['home'],history[i]['away']) and i not in x]},'five_on_five':{'season':summarize(rows),'last10':summarize([r for r in rows if r['game'] in recent]),'last5':summarize([r for r in rows if r['game'] in seq[-5:]]),'home':summarize([r for r in rows if r['venue']=='home']),'away':summarize([r for r in rows if r['venue']=='away']),'missing_game_ids':[i for i in seq if i not in x]},'goalie_actual_last3_within_team_last10':{k:v[-3:] for k,v in starts.items()},'regulation_last10':reg,'special_last10':{'pp_goals':pp[0],'pp_opportunities':pp[1],'pp_pct':100*pp[0]/pp[1] if pp[1] else None,'pk_pct':100*(1-against[0]/against[1]) if against[1] else None,'pk_goals_against':against[0],'pk_opportunities':against[1]},'hours_since_previous_start':(dt(target['start'])-dt(history[seq[-1]]['start'])).total_seconds()/3600 if seq else None,'previous_venue_team':history[seq[-1]]['home'] if seq else None,'missing':missing}
report={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'fixtures':[g['id'] for g in m['fixtures']],'teams':out,'errors':errors,'sources':['NHL official boxscore and play-by-play','MoneyPuck.com'],'limitations':['opponent residual descriptive not calibrated, prior UTC days only','goalie sample within team last10, not guaranteed three starts','start-to-start hours not actual rest','full-game special teams rates','no GSAx validation']}
Path('live-context.json').write_text(json.dumps(report))
print('RC4_LIVE_CONTEXT '+json.dumps({'teams':len(out),'games':len(data),'shot_games':len(x),'errors':errors,'coverage':{t:{'season':v['five_on_five']['season']['n'],'last10':v['five_on_five']['last10']['n'],'reg':len(v['regulation_last10']),'goalies':len(v['goalie_actual_last3_within_team_last10']),'missing':v['missing']} for t,v in out.items()}}))
