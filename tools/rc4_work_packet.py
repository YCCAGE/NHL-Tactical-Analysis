import json,sys,datetime,time
from pathlib import Path
from zoneinfo import ZoneInfo
from rc4_durable_store import verify,canonical,atomic
root=Path(sys.argv[1]);spec=json.loads(Path('docs/RC4_SHADOW_FIXTURE.json').read_text());t=time.perf_counter()
p=verify(root,spec['snapshot']);assert p['state']=='INTEGRATED_TEST_ONLY'
assert sorted(g['id'] for g in p['fixtures'])==spec['expected_fixture_ids']
assert len({g['id'] for g in p['fixtures']})==len(p['fixtures'])
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
out=Path('work-test-packet')
for g in p['fixtures']:
 assert dt(g['start']).astimezone(ZoneInfo('Asia/Seoul')).date().isoformat()==spec['target_date_kst']
 assert dt(p['published_at'])<dt(g['start'])
 assert set(g['teams'])=={g['home'],g['away']}
 for v in g['teams'].values():
  assert v['team_context'] is not None
  assert 'goalie_xg_recent_starts' in v
  assert 'projected_lineup' in v
  for seq in v['goalie_xg_recent_starts'].values():
   for r in seq:
    assert (r['source_gsax'] is not None)==(r['state']=='EVENT_RECONCILED_SOURCE_GSAX')
 atomic(out/(str(g['id'])+'.json'),canonical({'snapshot':spec['snapshot'],'state':'SHADOW_FIXED_INPUT_ONLY','fixture':g,'provenance':{k:v for k,v in p.items() if k!='fixtures'}}))
assert len(list(out.glob('*.json')))==len(p['fixtures'])
print('RC4_WORK_BOOTSTRAP '+json.dumps({'fixtures':len(p['fixtures']),'snapshot_hash':'PASS','kst_scope':'PASS','goalie_numeric_gate':'PASS','split_readback':'PASS','elapsed_ms':(time.perf_counter()-t)*1000,'state':'TEST_ONLY','model_parity':'NOT_TESTED'}))
