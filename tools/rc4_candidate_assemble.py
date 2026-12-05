"""Assemble candidate inputs and seven repairs; no model picks or production publication."""
import json,sys,datetime,collections,math
from pathlib import Path
from rc4_durable_store import canonical,atomic,digest
from rc4_opponent_analog import build as analog_build
from rc4_current_form import build as current_build
from rc4_decision_challenge import synthetic as challenge_test
def load(name,default=None):
 try:return json.loads(Path(name).read_text())
 except (OSError,ValueError):
  if default is not None:return default
  raise
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(name,obj):atomic(Path(name),canonical(obj))
mode=sys.argv[1]
m=load('live-manifest.json');ids={f['id'] for f in m['fixtures']}
if mode=='prepare':
 h=load('historical-unit-metrics.json',{'games':[]})
 for r in h['games']:
  if r.get('status')=='DERIVED' and (not r.get('linked') or r.get('clock_verification')!='PARTIAL_EVENT_IDENTITY_RECONCILED'):
   r['status']='RETRY_REQUIRED';r['reason']='no verified shot linkage; do not use zero xG as observed'
 save('historical-unit-metrics.json',h)
elif mode=='assemble':
 l=load('lineup-normalized.json',{});u=load('joined-units.json',{});h=load('historical-unit-metrics.json',{'games':[]});c=load('live-context.json',{});g=load('goalie-extract.json',{});d=load('direct-matchups.json',{})
 if set(c.get('fixtures',[]))!=ids:c={}
 if g.get('source_date')!=m['date']:g={}
 if not set(l.get('fixtures',[]))<=ids:l={};u={}
 gs={(r['game_id'],r['team']):r for r in g.get('rows',[])}
 hmap={r['id']:r for r in h['games']};assert not set(hmap)&ids
 now=stamp();fixtures=[];locked=[]
 for f in m['fixtures']:
  if dt(f['start'])<=dt(now):locked.append(f['id']);continue
  sides={}
  for t in (f['home'],f['away']):
   req=m['wanted'][t];ctx=c.get('teams',{}).get(t)
   coverage=[{k:v for k,v in hmap[i].items() if k not in ('units','matchups')} for i in req if i in hmap]
   sides[t]={'requested_game_ids':req,'requested_last10_ids':m['wanted10'][t],'historical_coverage':coverage,'projected_lineup':l.get('teams',{}).get(t),'historical_unit_metrics':u.get(t),'team_context':ctx,'goalie_candidate':gs.get((f['id'],t)),'goalie_xg_recent_starts':{} if not ctx else {pid:rows for pid,rows in ctx.get('goalie_actual_last3_within_team_last10',{}).items()}}
  fixtures.append(dict(f,teams=sides,direct_opposing_units=d.get(str(f['id']))))
 p={'schema':2,'state':'INTEGRATED_CANDIDATE_ONLY','published_at':now,'target_kst':m['target_kst'],'slate_et':m['date'],'fixtures':fixtures,'locked_during_collection':locked,'source_observations':{'manifest':m['observed_at'],'context':c.get('observed_at'),'lineup':l.get('observed_at'),'goalie':g.get('observed_at')},'limits':['test candidate, not prediction','fresh Work research required','no automatic PASS due to missing inputs']}
 assert fixtures
 save('candidate-base.json',p)
 print('RC4_CANDIDATE_BASE '+json.dumps({'fixtures':len(fixtures),'sides':sum(len(f['teams']) for f in fixtures),'context_sides':sum(v['team_context'] is not None for f in fixtures for v in f['teams'].values()),'lineup_sides':sum(v['projected_lineup'] is not None for f in fixtures for v in f['teams'].values()),'clock_games':sum(r.get('clock_verification')=='PARTIAL_EVENT_IDENTITY_RECONCILED' for r in h['games'])}))
elif mode=='finalize':
 p=load('candidate-base.json');h=load('historical-unit-metrics.json',{'games':[]});audit=load('goalie-personal-audit.json',{});scope=load('candidate-scope.json')
 from rc4_source_fallback import route
 fresh=route(datetime.date.fromisoformat(p['target_kst']),p['fixtures'],'normal')
 save('candidate-final-scope.json',fresh)
 pids={f['id'] for f in p['fixtures']};assert pids<=ids
 gp={(s['game_id'],s['team']):s for s in audit.get('sides',[])}
 # Personal goalie records replace the team-window candidates only when audited.
 for f in p['fixtures']:
  for t,v in f['teams'].items():
   s=gp.get((f['id'],t))
   v['goalie_xg_recent_starts']={str(i):audit['players'][str(i)]['starts'] for i in s['ids'] if str(i) in audit.get('players',{})} if s else {}
   v['personal_goalie_audit_state']='AVAILABLE_PARTIAL_OR_VERIFIED' if s else 'RETRY_REQUIRED'
   v['personal_goalie_audit']={str(i):audit['players'][str(i)] for i in s['ids'] if str(i) in audit.get('players',{})} if s else {}
   v['opponent_shot_profile']=s.get('opponent_5v5_model_shot_profile') if s else None
 # No false exact/current claim for missing team context.
 complete=[f for f in p['fixtures'] if all(v['team_context'] is not None for v in f['teams'].values())]
 partial=[f for f in p['fixtures'] if f not in complete]
 checked={}
 for f in complete:
  try:checked[f['id']]=current_build(dict(p,fixtures=[f]))[0]
  except (AssertionError,KeyError,TypeError,ValueError) as e:f['current_form_error']=str(e) or type(e).__name__;partial.append(f)
 analog=analog_build(p,{r['id']:r for r in h['games']})
 # Audit cache scope, actual observation time, conservation, and raw evidence hashes.
 # Candidate uses cold verified recomputation (no speed-driven reuse).
 dependencies={}
 for r in h['games']:
  assert r['id'] not in ids
  if r.get('status')=='DERIVED':
   assert r.get('conservation')=='PASS' and r.get('matchup_conservation')=='PASS'
   assert r.get('clock_verification_version')==1
  dependencies[str(r['id'])]={'record_sha256':digest(canonical(r)),'state':r.get('status'),'observed_at':r.get('observed_at'),'clock_state':r.get('clock_verification'),'source_hash':r.get('shot_source_sha256')}
 out=Path('candidate-work');out.mkdir(exist_ok=True)
 receipts=[]
 for f in p['fixtures']:
  i=f['id'];r=checked.get(i)
  # Current dossier excludes season aggregates. Missing current form stays explicit, never hide original source.
  current=r['current_dossier'] if r else {}
  if not r:
   for t,v in f['teams'].items():
    c=v.get('team_context') or {}
    current[t]={'recent_game_five_on_five':c.get('recent_game_five_on_five'),'requested_game_ids':v['requested_game_ids'],'requested_last10_ids':v['requested_last10_ids'],'projected_lineup':v.get('projected_lineup'),'historical_unit_metrics':v.get('historical_unit_metrics'),'regulation_last10':c.get('regulation_last10'),'special_last10':c.get('special_last10'),'goalie_candidate':v.get('goalie_candidate'),'direct_h2h':c.get('current_opponent_season_h2h'),'availability_state':'FRESH_EXTERNAL_CHECK_REQUIRED','state':'PARTIAL_RESEARCH_REQUIRED'}
  if current:
   for t,v in f['teams'].items():
    current[t]['personal_goalie_audit']=v['personal_goalie_audit'];current[t]['opponent_shot_profile']=v['opponent_shot_profile'];current[t]['historical_coverage']=v['historical_coverage']
  status='CURRENT_DOSSIER_AVAILABLE' if r else 'PARTIAL_RESEARCH_REQUIRED'
  current_record={'id':i,'home':f['home'],'away':f['away'],'start':f['start'],'status':status,'current_dossier':current,'direct_opposing_units':f.get('direct_opposing_units'),'analog_candidates':analog.get(str(i)),'scope_state':next((x for x in fresh['fixtures'] if x['id']==i),None),'deep_verified':False,'fresh_external_required':True,'reason':'machine evidence only; independent Work judgement and current evidence needed','missing_current_context':[t for t,v in f['teams'].items() if v['team_context'] is None],'form_error':f.get('current_form_error')}
  baseline={'id':i,'baseline_review_only':r['baseline_review_only'] if r else {t:{k:(v.get('team_context') or {}).get('five_on_five',{}).get(k) for k in ('season','home','away')} for t,v in f['teams'].items()},'diagnostic':r['diagnostic'] if r else None}
  for suffix,obj in [('current',current_record),('baseline',baseline),('raw-evidence',f)]:
   name=str(i)+'-'+suffix+'.json';b=canonical(obj);atomic(out/name,b);assert json.loads((out/name).read_bytes())==obj
   receipts.append({'id':i,'file':name,'sha256':digest(b),'bytes':len(b)})
 assert len(receipts)==3*len(pids)
 n=challenge_test()
 summary={'state':'INTEGRATED_CANDIDATE_ONLY','target_kst':p['target_kst'],'fixtures':len(pids),'current_form_ready':len(checked),'partial_research_required':len(pids)-len(checked),'analog_fixtures':len(analog),'personal_goalie_sides':len(gp),'historical_dependencies':len(dependencies),'source_scope_rows':len(scope['scope']['fixtures']),'final_scope_states':dict(collections.Counter(x['state'] for x in fresh['fixtures'])),'final_scope_unlisted_ids':fresh['unlisted_official_ids'],'final_scope_unmatched_external':len(fresh['unmatched_external']),'locked_during_collection':p['locked_during_collection'],'decision_validator_synthetic_cases':n,'deep_verified':0,'predictions_generated':0,'actual_independent_model_reassessments':0,'source_observations':p['source_observations'],'receipts':receipts,'dependencies':dependencies,'limitations':['not a production packet; artifact only','source fallback live scope only; other fields retain missing','clock checked xG and TOI partial, no independently validated model','cold recompute avoids stale cache; live correction-aware reuse not yet implemented','goalie same ET-date historical embargo can omit completed earlier games','no genuine blind inference or Work integration proven']}
 atomic(out/'manifest.json',canonical(summary))
 print('RC4_INTEGRATED_CANDIDATE '+json.dumps({k:v for k,v in summary.items() if k not in ('receipts','dependencies','limitations','source_observations')}))
else:raise ValueError(mode)
