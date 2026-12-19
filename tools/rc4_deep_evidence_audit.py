import json,datetime,collections
from pathlib import Path
m=json.loads(Path('live-manifest.json').read_text())
h=json.loads(Path('historical-unit-metrics.json').read_text())
byid={g['id']:g for g in h['games']}
rows=[]
for f in m['fixtures']:
 sides={}
 for t in (f['home'],f['away']):
  req=m['wanted'][t]
  found=[byid[i] for i in req if i in byid]
  verified=[g for g in found if g.get('clock_verification')=='PARTIAL_EVENT_IDENTITY_RECONCILED']
  sides[t]={'requested':req,'derived':[g['id'] for g in found if g['status']=='DERIVED'],'event_reconciled':[g['id'] for g in verified],'eligible_events':sum(g.get('eligible',0) for g in verified),'linked_events':sum(g.get('linked',0) for g in verified),'missing_or_unverified':[i for i in req if i not in {g['id'] for g in verified}],'remaining_limit':'full on-ice identity and continuous strength are not independently proven'}
 expected=[int(i) for i,g in m['history'].items() if {g['home'],g['away']}=={f['home'],f['away']}]
 rows.append({'id':f['id'],'official_state':f.get('official_state'),'official_state_observed_at':f.get('official_state_observed_at'),'sides':sides,'h2h_state':'NO_PRIOR_MATCHUP' if not expected else 'HISTORY_EXISTS','h2h_ids':expected,'deep_verified':False,'deep_reason':'requires independent fresh Work research, complete critical evidence and two-sided tactical QC; this is a machine evidence audit only'})
report={'state':'TEST_ONLY','fixtures':rows,'coverage':{'fixtures':len(rows),'official_states':sum(r['official_state'] in ('FUT','PRE') for r in rows),'derived_games':sum(g['status']=='DERIVED' for g in h['games']),'reconciled_games':sum(g.get('clock_verification')=='PARTIAL_EVENT_IDENTITY_RECONCILED' for g in h['games']),'linked_events':sum(g.get('linked',0) for g in h['games'] if g.get('clock_verification_version')==1),'deep_verified':0}}
Path('deep-evidence-audit.json').write_text(json.dumps(report))
print('RC4_DEEP_EVIDENCE_AUDIT '+json.dumps(report['coverage']))
assert all(r['official_state'] in ('FUT','PRE') for r in rows)
assert report['coverage']['linked_events']>0
