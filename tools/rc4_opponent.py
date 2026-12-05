import json,csv,io,zipfile,collections,math
from pathlib import Path
exec(Path('tools/rc4_historical_cutoff.py').read_text().split('b=get(')[0])
b=get('https://peter-tanner.com/moneypuck/downloads/shots_2026.zip',60000000)
lookup={str(i)[-5:]:i for i in history};lookup.update({str(i):i for i in history})
x=collections.defaultdict(lambda:[0.,0.])
with zipfile.ZipFile(io.BytesIO(b)) as z:
 n=next(n for n in z.namelist() if n.endswith('.csv'))
 assert z.getinfo(n).file_size<=250000000
 with z.open(n) as f:
  for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
   i=lookup.get(r['game_id'])
   if i is None or int(r['period'])>3 or float(r['homeSkatersOnIce'])!=5 or float(r['awaySkatersOnIce'])!=5 or float(r['homeEmptyNet']) or float(r['awayEmptyNet']):continue
   g=history[i];assert r['teamCode'] in (g['home'],g['away'])
   v=float(r['xGoal']);assert math.isfinite(v) and 0<=v<=1
   x[i][0 if r['teamCode']==g['home'] else 1]+=v
# Each opponent baseline uses only games before the evaluated game.
prior=collections.defaultdict(lambda:[0.,0.,0])
records=collections.defaultdict(list)
for i,g in sorted(history.items(),key=lambda a:a[1]['start']):
 if i not in x:continue
 h,a=g['home'],g['away'];hf,af=x[i]
 if hf+af<=0:continue
 for t,o,f,ag,venue in [(h,a,hf,af,'home'),(a,h,af,hf,'away')]:
  p=prior[o];opp_pct=100*p[0]/(p[0]+p[1]) if p[2]>=5 and p[0]+p[1]>0 else None
  pct=100*f/(f+ag)
  records[t].append({'game':i,'opponent':o,'venue':venue,'xgf':f,'xga':ag,'opponent_prior_n':p[2],'opponent_prior_pct':opp_pct,'residual_pp':pct-(100-opp_pct) if opp_pct is not None else None})
 for t,f,ag in [(h,hf,af),(a,af,hf)]:
  p=prior[t];p[0]+=f;p[1]+=ag;p[2]+=1
def summarize(seq):
 f=sum(r['xgf'] for r in seq);a=sum(r['xga'] for r in seq);valid=[r for r in seq if r['residual_pp'] is not None]
 return {'n':len(seq),'xgf_pct':round(100*f/(f+a),2) if f+a else None,'opponent_prior_mean':round(sum(r['opponent_prior_pct'] for r in valid)/len(valid),2) if valid else None,'mean_residual_pp':round(sum(r['residual_pp'] for r in valid)/len(valid),2) if valid else None,'adjustment_n':len(valid)}
out={}
for t in sorted({g[k] for g in fixtures for k in ('home','away')}):
 seq=records[t];out[t]={'season':summarize(seq),'last10':summarize(seq[-10:]),'last5':summarize(seq[-5:]),'home':summarize([r for r in seq if r['venue']=='home']),'away':summarize([r for r in seq if r['venue']=='away'])}
report={'teams':out,'games':len(x),'source':'MoneyPuck.com / NHL','scope':'descriptive opponent baseline residual, not calibrated predictive adjustment; simultaneous starts must be grouped before production'}
Path('opponent.json').write_text(json.dumps(report))
print('RC4_OPPONENT '+json.dumps(report))
assert all(v['last10']['n']==10 for v in out.values())
