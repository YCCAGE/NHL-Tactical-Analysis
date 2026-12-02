import json,csv,io,zipfile,collections,math
from pathlib import Path
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
context=json.loads(Path('verification/pregame/2026-12-01-context.json').read_text())
wanted={(str(s['game'])[-5:],str(pid)):s for v in context['teams'].values() for pid,seq in v['goalie_recent_starts'].items() for s in seq}
acc=collections.defaultdict(lambda:[0.,0,0,0.])
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'));assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
   try:k=(str(r['game_id'])[-5:],str(int(float(r['goalieIdForShot']))))
   except (ValueError,TypeError):continue
   if k not in wanted or int(r['period'])>4 or float(r['shotOnEmptyNet']):continue
   x=float(r['xGoal']);assert math.isfinite(x) and 0<=x<=1
   a=acc[k];a[0]+=x;a[1]+=int(float(r['goal']));a[2]+=int(float(r['shotWasOnGoal']));a[3]+=1
out=[]
for k,s in wanted.items():
 a=acc.get(k);out.append({'game':s['game'],'goalie':s['name'],'id':k[1],'coverage':'VERIFIED_GOAL_AND_SHOT_COUNTS' if a and a[1]==s['ga'] and a[2]==s['shots'] else 'REVIEW_REQUIRED','official_ga':s['ga'],'official_shots':s['shots'],'source_goal_count':a[1] if a else None,'source_shots':a[2] if a else None})
report={'source':'MoneyPuck.com / NHL','games_goalies':len(out),'matched':sum(x['coverage']=='VERIFIED_GOAL_AND_SHOT_COUNTS' for x in out),'rows':out,'scope':'coverage test before GSAx aggregation; no raw xG redistribution'}
Path('goalie-xg.json').write_text(json.dumps(report))
print('RC4_GOALIE_XG '+json.dumps(report))
