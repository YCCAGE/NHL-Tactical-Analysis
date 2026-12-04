"""Current-form dossier audit on frozen pregame data, no new predictions."""
import json,sys,datetime,math,collections
from pathlib import Path
from rc4_durable_store import verify
ENTRY={'path':'data/snapshots/slates/2026-12-03/e70c278dd89fe768b9e462b476a602d966e125a22ec0f1960818137d558e8f34.json','sha256':'e70c278dd89fe768b9e462b476a602d966e125a22ec0f1960818137d558e8f34','bytes':528290}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def pct(f,a):return 100*f/(f+a) if f+a>0 else None
def summarize(rows,expected):
 f=sum(r['xgf'] for r in rows);a=sum(r['xga'] for r in rows)
 return {'observed':len(rows),'expected':expected,'game_ids':[r['game'] for r in rows],'xgf':f if rows else None,'xga':a if rows else None,'xgf_pct':pct(f,a),'xgf_per_observed_game':f/len(rows) if rows else None,'xga_per_observed_game':a/len(rows) if rows else None,'coverage':'COMPLETE' if len(rows)==expected else 'PARTIAL','positive_games':sum(r['xgf']>r['xga'] for r in rows),'negative_games':sum(r['xgf']<r['xga'] for r in rows)}
def trend(rows,requested5):
 # Exact scheduled IDs, not last five available observations.
 last=[r for r in rows if r['game'] in requested5]
 earlier=[r for r in rows if r['game'] not in requested5]
 out={'last5':summarize(last,5),'previous5_nonoverlap':summarize(earlier,5),'last10':summarize(rows,10)}
 out['missing_last5_ids']=sorted(set(requested5)-{r['game'] for r in last})
 out['leave_one_out_last5']=[{'excluded':r['game'],'summary':summarize([q for q in last if q['game']!=r['game']],4)} for r in last]
 out['games']=[dict(r,xgf_pct=pct(r['xgf'],r['xga'])) for r in rows]
 # Existing opponent baseline is prior UTC days, not an independent vote.
 out['opponent_context']=[{'game':r['game'],'opponent':r['opponent'],'prior_pct':r.get('opponent_prior_pct'),'prior_n':r.get('opponent_prior_n'),'residual_pp':r.get('residual_pp')} for r in rows]
 return out
def unit_context(v,team,targets):
 groups=(v.get('projected_lineup') or {}).get('groups',{});joins=v.get('historical_unit_metrics') or {};out={}
 for k,g in groups.items():
  if not k.startswith(('f','d')):continue
  u=joins.get(k) or {};ids=u.get('game_ids',[])
  assert set(ids)<=set(v['requested_game_ids']) and not set(ids)&targets
  toi=u.get('toi_seconds',0);n=u.get('games',0)
  state='IDENTITY_UNRESOLVED' if not g.get('unit_key') else 'NO_EXACT_SAMPLE' if not toi else 'SMALL_SAMPLE' if toi<300 or n<2 else 'OBSERVED_PARTIAL'
  out[k]={'players':g.get('members',[]),'unit_key':g.get('unit_key'),'state':state,'toi_seconds':toi,'games':n,'game_ids':ids,'xgf':u.get('xgf') if toi else None,'xga':u.get('xga') if toi else None,'per_game':u.get('per_game',[]),'note':'small or missing sample does not establish weakness; partial event-clock coverage'}
 return out
def build(p):
 cutoff=dt(p['published_at']);targets={f['id'] for f in p['fixtures']};out=[]
 for f in p['fixtures']:
  assert cutoff<dt(f['start'])
  current={};baseline={}
  for team,v in f['teams'].items():
   c=v['team_context'];r=sorted(c['recent_game_five_on_five'],key=lambda z:z['start'])
   req=v['requested_game_ids'];assert len(req)<=5 and len(set(req))==len(req)
   assert len({x['game'] for x in r})==len(r) and len(r)<=10
   assert not {x['game'] for x in r}&targets
   assert all(dt(x['start'])<cutoff and x['xgf']>=0 and x['xga']>=0 for x in r)
   t=trend(r,req)
   if v.get('requested_last10_ids') is not None:
    allids=v['requested_last10_ids'];assert set(req)<=set(allids) and {x['game'] for x in r}<=set(allids)
    t['requested_last10_ids']=allids;t['missing_last10_ids']=sorted(set(allids)-{x['game'] for x in r})
   for window in ('last5','last10'):
    original=c['five_on_five'][window];s=t[window]
    assert original['n']==s['observed']
    if s['observed']:
     assert math.isclose(original['xgf'],s['xgf'],abs_tol=1e-8) and math.isclose(original['xga'],s['xga'],abs_tol=1e-8)
   current[team]={'opponent':f['away'] if team==f['home'] else f['home'],'trend':t,'projected_units':unit_context(v,team,targets),'direct_h2h':c['current_opponent_season_h2h'],'regulation_last10':c['regulation_last10'],'special_last10':c['special_last10'],'hours_since_previous_start':c['hours_since_previous_start'],'goalie_candidate':v.get('goalie_candidate'),'goalie_xg_recent_starts':v.get('goalie_xg_recent_starts'),'availability_state':'FRESH_EXTERNAL_CHECK_REQUIRED'}
   baseline[team]={k:c['five_on_five'][k] for k in ('season','home','away')}
  # Baseline is deliberately separate from the first-stage current dossier.
  h,a=f['home'],f['away']
  def gap(x,y):return None if x is None or y is None else x-y
  recent_gap=gap(current[h]['trend']['last5']['xgf_pct'],current[a]['trend']['last5']['xgf_pct'])
  season_gap=gap(baseline[h]['season']['xgf_pct'],baseline[a]['season']['xgf_pct'])
  recent10_gap=gap(current[h]['trend']['last10']['xgf_pct'],current[a]['trend']['last10']['xgf_pct'])
  out.append({'id':f['id'],'home':h,'away':a,'current_dossier':current,'direct_opposing_units':f.get('direct_opposing_units'),'baseline_review_only':baseline,'diagnostic':{'last5_home_minus_away_pp':recent_gap,'last10_home_minus_away_pp':recent10_gap,'season_home_minus_away_pp':season_gap,'recent_season_conflict':recent_gap is not None and season_gap is not None and recent_gap*season_gap<0,'last5_last10_conflict':recent_gap is not None and recent10_gap is not None and recent_gap*recent10_gap<0},'decision':'NOT_INFERRED'})
 return out
def synthetic():
 rows=[{'game':i,'xgf':2.,'xga':1.,'opponent':'X'} for i in (1,2,3,4,6,7,8,9,10)]
 r=trend(rows,[5,6,7,8,9])
 assert r['last5']['observed']==4 and r['missing_last5_ids']==[5]
 assert r['previous5_nonoverlap']['observed']==5
 assert r['last5']['game_ids']==[6,7,8,9]
 assert summarize([],5)['xgf'] is None
 assert len(r['leave_one_out_last5'])==4
if __name__=='__main__':
 synthetic();root=Path(sys.argv[1]);p=verify(root,ENTRY);rows=build(p)
 # Separate files allow first analysis without baseline visibility; not proof of model isolation.
 current=[{k:v for k,v in f.items() if k not in ('baseline_review_only','diagnostic')} for f in rows]
 baseline=[{k:f[k] for k in ('id','home','away','baseline_review_only','diagnostic')} for f in rows]
 Path('current-form-dossier.json').write_text(json.dumps({'state':'FIXED_INPUT_TEST_ONLY','snapshot':ENTRY,'fixtures':current}))
 Path('current-form-baseline-review.json').write_text(json.dumps({'state':'FIXED_INPUT_TEST_ONLY','snapshot':ENTRY,'fixtures':baseline}))
 sides=[v for f in rows for v in f['current_dossier'].values()]
 print('RC4_CURRENT_FORM '+json.dumps({'fixtures':len(rows),'sides':len(sides),'complete_last5':sum(s['trend']['last5']['coverage']=='COMPLETE' for s in sides),'complete_last10':sum(s['trend']['last10']['coverage']=='COMPLETE' for s in sides),'season_recent_conflicts':sum(f['diagnostic']['recent_season_conflict'] for f in rows),'recent_window_conflicts':sum(f['diagnostic']['last5_last10_conflict'] for f in rows),'small_unit_samples':sum(u['state']=='SMALL_SAMPLE' for s in sides for u in s['projected_units'].values()),'missing_or_unresolved_units':sum(u['state'] in ('NO_EXACT_SAMPLE','IDENTITY_UNRESOLVED') for s in sides for u in s['projected_units'].values()),'original_recent_aggregate_match':True,'predictions_generated':0}))
 assert len(rows)==12 and len(sides)==24
