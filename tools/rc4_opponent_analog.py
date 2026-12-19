"""Descriptive opponent analog retrieval, not a forecast or direct matchup."""
import json,math,collections,sys
from pathlib import Path
from rc4_durable_store import verify
def uid(kind,players):return (kind,tuple(sorted(players)))
def profile(rows):
 t=sum(r['toi_seconds'] for _,r in rows)
 if not t:return None
 f=sum(r['xgf'] for _,r in rows);a=sum(r['xga'] for _,r in rows)
 return {'games':len({i for i,_ in rows}),'game_ids':sorted({i for i,_ in rows}),'toi_seconds':t,'xgf':f,'xga':a,'xgf60':3600*f/t,'xga60':3600*a/t}
def distance(a,b,keys):
 # Relative absolute difference, symmetric and bounded; no fitted predictive weights.
 return sum(abs(a[k]-b[k])/max(abs(a[k]),abs(b[k]),.1) for k in keys)/len(keys)
def team_profile(rows,excluded=None):
 rows=[r for r in rows if r['game']!=excluded]
 if len(rows)<4:return None
 return {'n':len(rows),'game_ids':[r['game'] for r in rows],'xgf_per_game':sum(r['xgf'] for r in rows)/len(rows),'xga_per_game':sum(r['xga'] for r in rows)/len(rows)}
def build(packet,games):
 idx=collections.defaultdict(list)
 for g in games.values():
  if g.get('status')!='DERIVED':continue
  for u in g.get('units',[]):
   idx[(u['team_abbrev'],uid(u['kind'],u['players']))].append((g['id'],u))
 contexts={t:v['team_context'] for f in packet['fixtures'] for t,v in f['teams'].items() if v.get('team_context')}
 result={}
 for f in packet['fixtures']:
  sides={}
  for t,o in ((f['home'],f['away']),(f['away'],f['home'])):
   own=f['teams'][t];opp=f['teams'][o]
   req=set(own['requested_game_ids']);oreq=set(opp['requested_game_ids'])
   # Team analogs: compare current pretarget recent rates, not prior strength at the old game date.
   rows=(own.get('team_context') or {}).get('recent_game_five_on_five',[])
   target=team_profile((opp.get('team_context') or {}).get('recent_game_five_on_five',[]))
   analogs=[]
   if target:
    for r in rows:
     other=r['opponent']
     if other==o:continue
     ap=team_profile(contexts.get(other,{}).get('recent_game_five_on_five',[]),r['game'])
     if not ap:continue
     delta=distance(target,ap,('xgf_per_game','xga_per_game'))
     analogs.append({'game_id':r['game'],'opponent':other,'venue':r['venue'],'own_xgf':r['xgf'],'own_xga':r['xga'],'opponent_profile_excludes_encounter':ap,'distance':delta})
   analogs.sort(key=lambda r:(r['distance'],r['game_id']))
   groups={}
   og=(own.get('projected_lineup') or {}).get('groups',{});tg=(opp.get('projected_lineup') or {}).get('groups',{})
   for gk,gv in og.items():
    if not gk.startswith(('f','d')) or not gv.get('unit_key'):continue
    uk=uid(gk[0].upper(),gv['unit_key'])
    for tk,tv in tg.items():
     if not tk.startswith(('f','d')) or not tv.get('unit_key'):continue
     vk=uid(tk[0].upper(),tv['unit_key'])
     target_rows=[(i,u) for i,u in idx.get((o,vk),[]) if i in oreq]
     tp=profile(target_rows)
     key=gk+'__'+tk
     candidates=[]
     if not tp or tp['toi_seconds']<300 or tp['games']<2:
      groups[key]={'state':'TARGET_SAMPLE_SMALL_OR_ABSENT','target_profile':tp};continue
     for i in req:
      g=games.get(i,{})
      if g.get('status')!='DERIVED' or 'matchups' not in g:continue
      if t not in (g.get('home'),g.get('away')):continue
      reverse=g['away']==t
      other=g['home'] if reverse else g['away']
      if other==o:continue
      for r in g['matchups']:
       home=uid(r['home_kind'],r['home_players']);away=uid(r['away_kind'],r['away_players'])
       ownkey,otherkey=(away,home) if reverse else (home,away)
       if ownkey!=uk or otherkey[0]!=vk[0] or r['toi_seconds']<60:continue
       # Profile from different pretarget games; never use encounter to construct analog.
       ap=profile([(j,u) for j,u in idx.get((other,otherkey),[]) if j!=i])
       if not ap or ap['toi_seconds']<300 or ap['games']<2:continue
       delta=distance(tp,ap,('xgf60','xga60'))
       candidates.append({'game_id':i,'opponent':other,'opponent_players':list(otherkey[1]),'toi_seconds':r['toi_seconds'],'own_xgf':r['away_xg'] if reverse else r['home_xg'],'own_xga':r['home_xg'] if reverse else r['away_xg'],'analog_profile':ap,'distance':delta,'encounter_clock':g.get('clock_verification','UNVERIFIED')})
     candidates.sort(key=lambda r:(r['distance'],-r['toi_seconds'],r['game_id']))
     groups[key]={'state':'ANALOG_CANDIDATES_ONLY' if candidates else 'NO_COMPARABLE_UNIT_SAMPLE','target_profile':tp,'candidate_count':len(candidates),'closest':candidates[:3]}
   sides[t]={'opponent':o,'team_target_profile':target,'team_analogs':analogs[:3],'unit_pair_analogs':groups}
  result[str(f['id'])]={'home':f['home'],'away':f['away'],'sides':sides}
 return result
if __name__=='__main__':
 root=Path(sys.argv[1]);index=json.loads((root/'data/index.json').read_text());packet=verify(root,index['latest_test'])
 assert packet['state']=='INTEGRATED_TEST_ONLY'
 # Fetch only historical records with matching immutable snapshot scope; never use later observations.
 import datetime
 def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
 requested={i for f in packet['fixtures'] for v in f['teams'].values() for i in v['requested_game_ids']}
 games={}
 for k,e in index.get('unit_cache',{}).items():
  if int(k) not in requested:continue
  g=verify(root,e)
  if g.get('observed_at') and dt(g['observed_at'])<=dt(packet['published_at']):games[g['id']]=g
 r=build(packet,games)
 summary={'fixtures':len(r),'historical_records':len(games),'team_analog_sides':sum(bool(v['team_analogs']) for f in r.values() for v in f['sides'].values()),'unit_analog_pairs':sum(x['state']=='ANALOG_CANDIDATES_ONLY' for f in r.values() for v in f['sides'].values() for x in v['unit_pair_analogs'].values()),'no_prior_fixture_sides_with_team_analog':sum(bool(v['team_analogs']) for f in packet['fixtures'] if (f.get('direct_opposing_units') or {}).get('state')=='NO_PRIOR_MATCHUP' for v in r[str(f['id'])]['sides'].values())}
 Path('analog-matchups.json').write_text(json.dumps({'state':'TEST_ONLY','snapshot':index['latest_test'],'fixtures':r,'limitations':['current pretarget profiles, not historical as-of encounter strength','nearest does not imply similar enough or causal matchup','unit rates use linked xG and partial clock/TOI coverage','team xG per game not per60','candidate rows overlap; no summing across pairs','no inferred playing style or probability']}))
 print('RC4_ANALOG_MATCHUPS '+json.dumps(summary))
 assert len(r)==len(packet['fixtures'])
 for f in r.values():
  for v in f['sides'].values():
   for x in v['unit_pair_analogs'].values():
    for a in x.get('closest',[]):assert a['game_id'] not in a['analog_profile']['game_ids'] and a['opponent']!=v['opponent']
