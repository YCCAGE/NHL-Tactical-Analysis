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
 def optional(path):
  try:return load(path)
  except (OSError,ValueError):return {}
 context=optional('live-context.json');goalies=optional('goalie-extract.json');direct=optional('direct-matchups.json');postgame=optional('postgame-recent.json');gx=optional('live-goalie-xg.json')
 if set(gx.get('fixtures',[]))!={g['id'] for g in m['fixtures']}:gx={}
 gx_by_team={}
 for r in gx.get('rows',[]):gx_by_team.setdefault(r['team'],{}).setdefault(str(r['goalie_id']),[]).append(r)
 if set(context.get('fixtures',[]))!={g['id'] for g in m['fixtures']}:context={}
 if goalies.get('source_date')!=m['date']:goalies={}
 goalie_map={(r['game_id'],r['team']):r for r in goalies.get('rows',[])}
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
   coverage=[{k:v for k,v in x.items() if k not in ('units','matchups')} for x in h['games'] if x['id'] in requested]
   sides[t]={'projected_lineup':l['teams'].get(t),'historical_unit_metrics':u.get(t),'requested_game_ids':requested,'historical_coverage':coverage,'team_context':context.get('teams',{}).get(t),'goalie_candidate':goalie_map.get((g['id'],t)),'goalie_xg_recent_starts':gx_by_team.get(t,{})}
  fixtures.append(dict(g,direct_opposing_units=direct.get(str(g['id'])),pregame_clock_state='BEFORE_SCHEDULED_START' if dt(g['start'])>now and g['id'] in l['fixtures'] else 'NOT_ELIGIBLE',teams=sides))
 packet={'schema':1,'state':'INTEGRATED_TEST_ONLY','source_run':int(os.environ['GITHUB_RUN_ID']),'observed_at':m['observed_at'],'lineup_observed_at':l['observed_at'],'published_at':now.isoformat(),'slate_et':m['date'],'fixtures':fixtures,'context_observed_at':context.get('observed_at'),'goalie_observed_at':goalies.get('observed_at'),'context_errors':context.get('errors',{}),'context_limitations':context.get('limitations',[]),'goalie_source':goalies.get('source'),'goalie_xg_source':gx.get('source'),'goalie_xg_observed_at':gx.get('observed_at'),'goalie_xg_source_hash':gx.get('source_hash'),'goalie_xg_scope':gx.get('scope'),'coverage':{'team_context':sum(v['team_context'] is not None for g in fixtures for v in g['teams'].values()),'goalie_candidates':sum(v['goalie_candidate'] is not None for g in fixtures for v in g['teams'].values()),'expected_team_sides':2*len(fixtures),'goalie_xg_rows':len(gx.get('rows',[])),'goalie_xg_event_reconciled':sum(r['state']=='EVENT_RECONCILED_SOURCE_GSAX' for r in gx.get('rows',[])),'direct_matchup_records':sum(bool(g['direct_opposing_units'] and g['direct_opposing_units']['exact_current_opposing_units']) for g in fixtures)},'limitations':['not an execution packet','official last-second state and independent xG event clock unverified','lineup source projections not confirmed','GSAx coverage partial; model not independently validated; injury cross-check pending','goalie last3 restricted to team last10; start-to-start hours not actual rest']}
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
 # Keep actual outcomes separate from all pregame evidence.
 results=dict(index.get('postgame_results',{}))
 for g in postgame.get('games',[]):
  ref=immutable(root,'postgame/'+str(g['id']),g)
  prev=results.get(str(g['id']))
  if prev and verify(root,prev).get('state')=='OFFICIAL_REGULATION_RECONCILED' and g.get('state')!='OFFICIAL_REGULATION_RECONCILED':continue
  results[str(g['id'])]=ref
 index['postgame_results']=results
 gxrefs=dict(index.get('goalie_xg_records',{}))
 for r in gx.get('rows',[]):
  k=str(r['game'])+'-'+str(r['goalie_id'])
  obj=dict(r,source_hash=gx.get('source_hash'),scope=gx.get('scope'))
  ref=immutable(root,'goalie-xg/'+k,obj)
  prev=gxrefs.get(k)
  if prev and verify(root,prev).get('state')=='EVENT_RECONCILED_SOURCE_GSAX' and r.get('state')!='EVENT_RECONCILED_SOURCE_GSAX':continue
  gxrefs[k]=ref
 index['goalie_xg_records']=gxrefs
 index['latest_test']=dict(entry,state=packet['state'],source_run=packet['source_run'],slate_et=m['date'])
 index['state']='TEST_ONLY'
 atomic(index_path,canonical(index))
 assert verify(root,entry)==packet
 print('RC4_AUTO_PUBLISH '+json.dumps({'entry':entry,'fixtures':len(fixtures),'cache_games':len(refs),'state':packet['state'],'coverage':packet['coverage'],'postgame_records':len(results)}))
elif sys.argv[1]=='verify':
 index=read_index()
 assert index['latest_live'] is None
 p=verify(root,index['latest_test'])
 assert p['source_run']==int(os.environ['GITHUB_RUN_ID'])
 for e in index['unit_cache'].values():verify(root,e)
 for e in index.get('postgame_results',{}).values():verify(root,e)
 for e in index.get('goalie_xg_records',{}).values():verify(root,e)
 print('RC4_REMOTE_READBACK PASS')
else:raise ValueError('mode')
