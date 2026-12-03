import json,os,sys,datetime
from pathlib import Path
from rc4_durable_store import canonical,atomic,immutable,verify
root=Path(sys.argv[2])
index_path=root/'data/index.json'
def read_index():
 return json.loads(index_path.read_text())
def load(p):
 return json.loads(Path(p).read_text())
if sys.argv[1]=='restore':
 index=read_index()
 refs=index.get('unit_cache',{})
 games={k:verify(root,v) for k,v in refs.items()}
 atomic(Path('live-unit-cache.json'),canonical({'schema':1,'games':games}))
 print('RC4_CACHE_RESTORE '+json.dumps({'games':len(games)}))
elif sys.argv[1]=='publish':
 index=read_index()
 assert index.get('latest_live') is None
 m=load('live-manifest.json');l=load('lineup-normalized.json');u=load('joined-units.json');h=load('historical-unit-metrics.json')
 cache=load('live-unit-cache.json')
 assert cache['schema']==1
 ids={g['id'] for g in m['fixtures']}
 assert set(l['fixtures']).issubset(ids)
 assert len(ids)==len(m['fixtures']) and ids
 now=datetime.datetime.now(datetime.timezone.utc)
 def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
 # Only a pregame candidate is eligible. This is not an official last-second state check.
 fixtures=[]
 for g in m['fixtures']:
  sides={}
  for t in (g['away'],g['home']):
   requested=m['wanted'][t]
   coverage=[{k:v for k,v in x.items() if k!='units'} for x in h['games'] if x['id'] in requested]
   sides[t]={'projected_lineup':l['teams'].get(t),'historical_unit_metrics':u.get(t),'requested_game_ids':requested,'historical_coverage':coverage}
  fixtures.append(dict(g,pregame_clock_state='BEFORE_SCHEDULED_START' if dt(g['start'])>now and g['id'] in l['fixtures'] else 'NOT_ELIGIBLE',teams=sides))
 packet={'schema':1,'state':'PARTIAL_TEST_ONLY','source_run':int(os.environ['GITHUB_RUN_ID']),'observed_at':m['observed_at'],'lineup_observed_at':l['observed_at'],'published_at':now.isoformat(),'slate_et':m['date'],'fixtures':fixtures,'limitations':['not an execution packet','official last-second state and independent xG event clock unverified','lineup source projections not confirmed','team, goalie, special teams, opponent and rest not yet integrated']}
 entry=immutable(root,'snapshots/slates/'+m['date'],packet)
 # Preserve every distinct derived game version, including failure observations.
 refs=dict(index.get('unit_cache',{}))
 for k,g in cache['games'].items():
  assert str(g['id'])==k
  candidate=immutable(root,'units/'+k,g)
  previous=refs.get(k)
  if previous and verify(root,previous).get('status')=='DERIVED' and g.get('status')!='DERIVED':continue
  refs[k]=candidate
 index['unit_cache']=refs
 index['latest_test']=dict(entry,state=packet['state'],source_run=packet['source_run'],slate_et=m['date'])
 index['state']='TEST_ONLY'
 atomic(index_path,canonical(index))
 assert verify(root,entry)==packet
 print('RC4_AUTO_PUBLISH '+json.dumps({'entry':entry,'fixtures':len(fixtures),'cache_games':len(refs),'state':packet['state']}))
elif sys.argv[1]=='verify':
 index=read_index()
 assert index['latest_live'] is None
 p=verify(root,index['latest_test'])
 assert p['source_run']==int(os.environ['GITHUB_RUN_ID'])
 for e in index['unit_cache'].values():verify(root,e)
 print('RC4_REMOTE_READBACK PASS')
else:raise ValueError('mode')
