"""Structural decision audit; never claims semantic correctness or predictive calibration."""
import json,sys,datetime,collections,copy
from pathlib import Path
from rc4_durable_store import canonical,digest
SIDES={'HOME_REG','AWAY_REG','DRAW'}
def dt(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
def nonempty(x):return isinstance(x,str) and bool(x.strip())
def validate(c):
 issues=[]
 def need(ok,msg):
  if not ok:issues.append(msg)
 def before(a,b):
  try:return dt(a)<=dt(b)
  except (ValueError,TypeError,AttributeError):return False
 need(c.get('market')=='REG_3WAY_60','MARKET')
 need(c.get('game_id') is not None and c.get('home')!=c.get('away'),'IDENTITY')
 cutoff=c.get('cutoff_utc');start=c.get('start_utc')
 need(before(cutoff,start) and cutoff!=start,'PREGAME_CUTOFF')
 facts=c.get('facts',[]);byid={f.get('id'):f for f in facts}
 need(len(byid)==len(facts) and None not in byid,'FACT_ID_DUPLICATE_OR_MISSING')
 for f in facts:
  need(nonempty(f.get('source')) and nonempty(f.get('claim')) and before(f.get('observed_at'),cutoff),'FACT_PROVENANCE')
  need(f.get('state') in ('VERIFIED_OFFICIAL','SOURCE_REPORTED','PROJECTED','CONFLICT','PARTIAL','MISSING'),'FACT_STATE')
 def casecheck(cases,label):
  need(set(cases)==SIDES,label+'_THREE_CASES')
  for side,case in cases.items():
   need(nonempty(case.get('lead_or_equalize')) and nonempty(case.get('retain_or_break_tie')) and nonempty(case.get('failure_condition')),label+'_PATH_'+side)
   refs=case.get('fact_ids',[])
   need(bool(refs) and all(x in byid for x in refs),label+'_FACT_LINK_'+side)
 first=c.get('first',{});second=c.get('independent_reassessment',{});challenge=c.get('challenge',{});final=c.get('final',{})
 casecheck(first.get('cases',{}),'FIRST')
 casecheck(second.get('cases',{}),'REASSESS')
 def order(stage):
  x=stage.get('order',[]);return len(x)==3 and set(x)==SIDES
 for label,stage in [('FIRST',first),('REASSESS',second),('FINAL',final)]:
  need(order(stage),label+'_ORDER')
 need(first.get('facts_sha256')==digest(canonical(facts)), 'FIRST_FACTS_LOCK')
 need(second.get('facts_sha256')==first.get('facts_sha256'),'REASSESS_FACTS_CHANGED')
 # Structural receipt only: no proof of true model isolation.
 need(second.get('prior_direction_hidden') is True and nonempty(second.get('execution_ref')) and second.get('execution_ref')!=first.get('execution_ref'),'INDEPENDENT_REASSESSMENT_NOT_RECORDED')
 need(before(first.get('recorded_at'),second.get('recorded_at')) and before(second.get('recorded_at'),final.get('recorded_at')) and before(final.get('recorded_at'),cutoff),'STAGE_TIME_ORDER')
 counter=challenge.get('strongest_cases',{})
 need(set(counter)==SIDES,'CHALLENGE_ALL_THREE')
 for side,case in counter.items():
  need(nonempty(case.get('mechanism')) and bool(case.get('fact_ids')) and all(x in byid for x in case.get('fact_ids',[])),'CHALLENGE_LINK_'+side)
 opposing=challenge.get('material_conflicts',[]);responses=final.get('conflict_resolution',[])
 oids={x.get('id') for x in opposing};response_ids={x.get('id') for x in responses}
 need(len(oids)==len(opposing) and None not in oids and len(response_ids)==len(responses) and None not in response_ids and oids==response_ids,'UNRESOLVED_OR_DUPLICATE_CONFLICT')
 for x in opposing:
  refs=x.get('fact_ids',[])
  need(bool(refs) and all(k in byid for k in refs) and nonempty(x.get('mechanism')),'MATERIAL_CONFLICT_PROVENANCE')
 for x in responses:
  need(x.get('disposition') in ('ACCEPTED','REJECTED_WITH_EVIDENCE','UNRESOLVED_LIMITED') and nonempty(x.get('effect_on_paths')) and nonempty(x.get('reason')),'CONFLICT_NOT_EXPLAINED')
  refs=x.get('fact_ids',[])
  need(bool(refs) and all(k in byid for k in refs),'RESOLUTION_FACT_LINK')
  # No single confidence-only answer to a materially contradictory fact.
  need(x.get('reopened') is True,'MATERIAL_CONFLICT_NOT_REOPENED')
 need(nonempty(final.get('comparison')) and nonempty(final.get('remaining_uncertainty')),'FINAL_COMPARISON_MISSING')
 if order(first) and order(second) and order(final):
  if first['order'][0]!=second['order'][0]:
   need(nonempty(final.get('disagreement_resolution')),'BLIND_DISAGREEMENT_UNRESOLVED')
  action='HOLD' if first['order'][0]==final['order'][0] else 'FLIP'
  need(final.get('action')==action,'HOLD_FLIP_INCONSISTENT')
  need(nonempty(final.get('why_not_alternative')),'ALTERNATIVE_NOT_ADDRESSED')
 if any(x.get('disposition')=='UNRESOLVED_LIMITED' for x in responses):
  need(final.get('confidence') in ('LOW_CONFIDENCE','CONDITIONAL'),'UNRESOLVED_MATERIAL_CONFLICT_CONFIDENCE')
 return issues
def synthetic():
 stamp='2026-12-03T20:00:00Z';cut='2026-12-03T20:05:00Z'
 fs=[{'id':'a','claim':'synthetic home chance creation','source':'synthetic fixture only','observed_at':stamp,'state':'PARTIAL'},{'id':'b','claim':'synthetic away countercase','source':'synthetic fixture only','observed_at':stamp,'state':'PARTIAL'}]
 cases={k:{'lead_or_equalize':'synthetic lead path','retain_or_break_tie':'synthetic retention','failure_condition':'synthetic failure','fact_ids':['a','b']} for k in SIDES}
 order=['HOME_REG','AWAY_REG','DRAW']
 c={'game_id':1,'home':'H','away':'A','market':'REG_3WAY_60','start_utc':'2026-12-04T00:00:00Z','cutoff_utc':cut,'facts':fs,
 'first':{'cases':cases,'order':order,'facts_sha256':digest(canonical(fs)),'execution_ref':'synthetic-A','recorded_at':stamp},
 'independent_reassessment':{'cases':cases,'order':['AWAY_REG','HOME_REG','DRAW'],'facts_sha256':digest(canonical(fs)),'execution_ref':'synthetic-B','prior_direction_hidden':True,'recorded_at':'2026-12-03T20:01:00Z'},
 'challenge':{'strongest_cases':{k:{'mechanism':'synthetic challenge','fact_ids':['a','b']} for k in SIDES},'material_conflicts':[{'id':'c','fact_ids':['b'],'mechanism':'synthetic opposing fact'}]},
 'final':{'order':order,'action':'HOLD','comparison':'synthetic full comparison','remaining_uncertainty':'synthetic uncertainty','disagreement_resolution':'synthetic disagreement considered','why_not_alternative':'synthetic rejection mechanism','confidence':'LOW_CONFIDENCE','recorded_at':'2026-12-03T20:02:00Z','conflict_resolution':[{'id':'c','disposition':'REJECTED_WITH_EVIDENCE','effect_on_paths':'synthetic reassessment','reason':'synthetic reason','fact_ids':['a','b'],'reopened':True}]}}
 assert not validate(c),validate(c)
 flip=copy.deepcopy(c);flip['final']['order']=['AWAY_REG','HOME_REG','DRAW'];flip['final']['action']='FLIP';assert not validate(flip)
 draw=copy.deepcopy(c);draw['final']['order']=['DRAW','AWAY_REG','HOME_REG'];draw['final']['action']='FLIP';assert not validate(draw)
 tests=[('material_not_reopened',lambda q:q['final']['conflict_resolution'][0].update(reopened=False),'MATERIAL_CONFLICT_NOT_REOPENED'),
 ('hidden_prior_missing',lambda q:q['independent_reassessment'].update(prior_direction_hidden=False),'INDEPENDENT_REASSESSMENT_NOT_RECORDED'),
 ('same_execution',lambda q:q['independent_reassessment'].update(execution_ref='synthetic-A'),'INDEPENDENT_REASSESSMENT_NOT_RECORDED'),
 ('missing_draw',lambda q:q['independent_reassessment']['cases'].pop('DRAW'),'REASSESS_THREE_CASES'),
 ('unresolved_disagreement',lambda q:q['final'].pop('disagreement_resolution'),'BLIND_DISAGREEMENT_UNRESOLVED'),
 ('missing_conflict',lambda q:q['final'].update(conflict_resolution=[]),'UNRESOLVED_OR_DUPLICATE_CONFLICT'),
 ('post_cutoff',lambda q:q['facts'][0].update(observed_at='2026-12-04T01:00:00Z'),'FACT_PROVENANCE'),
 ('wrong_market',lambda q:q.update(market='ML'),'MARKET'),
 ('unresolved_overconfidence',lambda q:(q['final']['conflict_resolution'][0].update(disposition='UNRESOLVED_LIMITED'),q['final'].update(confidence='SUPPORTED')),'UNRESOLVED_MATERIAL_CONFLICT_CONFIDENCE')]
 for name,mut,expected in tests:
  q=copy.deepcopy(c);mut(q);assert expected in validate(q),(name,validate(q))
 return len(tests)+3
def legacy(root):
 base=root/'data/shadow/work-runs/2026-12-04'
 d=base/'manual-20261203T071050Z';m=base/'final-20261204-0820KST'
 old={r['game_id']:r for p in sorted(d.glob('0[1-6]-*.json')) for r in json.loads(p.read_text())['predictions']}
 new={r['game']:r for p in sorted(m.glob('0[1-6]-*.json')) for r in json.loads(p.read_text())}
 oldrank={r['id']:r for r in json.loads((d/'ranked-predictions-r2.json').read_text())['rank']}
 newrank={r['game']:r for r in json.loads((m/'final-rank.json').read_text())['rows']}
 assert set(old)==set(new)==set(oldrank)==set(newrank) and len(old)==12
 report=[]
 for i,a in old.items():
  b=new[i];r=oldrank[i];s=newrank[i]
  assert a['home']==b['home_team']==s['home'] and a['away']==b['away_team']==s['away']
  assert a['market']==b['market']==s['market']=='REG_3WAY_60'
  assert r['selected_team']==b['previous_team']==s['old_pick'] and b['pick']==s['pick']
  assert dt(a['recorded_utc'])<dt(a['start_utc']) and dt(b['observation_cutoff_utc'])<dt(b['start_utc'])
  report.append({'id':i,'home':a['home'],'away':a['away'],'first_order':a['first_order'],'first_final_order':a['final_order'],'first_challenge':a.get('challenge'),'first_collision':a.get('collision'),'old_pick':r['selected_team'],'new_pick':s['pick'],'old_rank':r['rank'],'new_rank':s['rank'],'action':'HOLD' if r['selected_team']==s['pick'] else 'FLIP','first_paths_present':all(nonempty(a.get(k)) for k in ('home_path','away_path','draw_path')),'morning_paths_present':all(nonempty(b.get(k)) for k in ('home','away','draw')),'morning_reason_present':nonempty(b.get('decision')),'morning_reason':b.get('decision'),'morning_source_count':len(b.get('source_urls',[])),'structured_conflict_ledger_present':bool(b.get('challenge') and b.get('conflict_resolution')),'blind_receipt_present':bool(b.get('independent_reassessment')),'semantic_audit':'NOT_PERFORMED'})
 return report
if __name__=='__main__':
 n=synthetic();rows=legacy(Path(sys.argv[1]))
 result={'state':'STRUCTURAL_TEST_ONLY','synthetic_cases':n,'fixtures':rows,'limitations':['legacy files have narrative reasons, not independent blinded judgment receipts','no semantic correctness or materiality verified by schema','no game outcomes or new picks used','hold and flip both valid if supported','separate Work inference and verified source facts required']}
 Path('decision-challenge-audit.json').write_text(json.dumps(result))
 print('RC4_DECISION_CHALLENGE '+json.dumps({'synthetic_cases_passed':n,'fixtures':len(rows),'holds':sum(r['action']=='HOLD' for r in rows),'flips':sum(r['action']=='FLIP' for r in rows),'first_three_paths':sum(r['first_paths_present'] for r in rows),'morning_three_paths':sum(r['morning_paths_present'] for r in rows),'morning_reason':sum(r['morning_reason_present'] for r in rows),'structured_conflict_ledgers':sum(r['structured_conflict_ledger_present'] for r in rows),'independent_receipts':sum(r['blind_receipt_present'] for r in rows),'semantic_validated':0}))
