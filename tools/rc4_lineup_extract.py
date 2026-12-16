exec(open('tools/rc4_availability_schema.py').read().split('urls=')[0])
import unicodedata
from zoneinfo import ZoneInfo
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',s or '').casefold() if c.isascii() and c.isalnum())
def props(url):
 b=get(url);p=Parser();p.feed(b.decode('utf8','replace'))
 for s in p.scripts:
  try:
   x=json.loads(s).get('props',{}).get('pageProps')
   if x:return x,hashlib.sha256(b).hexdigest()
  except (ValueError,AttributeError):pass
 raise ValueError('pageProps missing')
now=datetime.datetime.now(datetime.timezone.utc);date=now.astimezone(ZoneInfo('America/New_York')).date().isoformat()
import os
manifest=json.loads(Path('live-manifest.json').read_text()) if os.environ.get('RC4_LIVE')=='1' else None
if manifest:date=manifest['date']
d,_=props('https://www.dailyfaceoff.com/starting-goalies/'+date)
if manifest and os.environ.get('RC4_INTEGRATION_CANDIDATE')=='1':
 fixtures=[{'id':g['id'],'homeTeam':{'abbrev':g['home']},'awayTeam':{'abbrev':g['away']}} for g in manifest['fixtures'] if datetime.datetime.fromisoformat(g['start'].replace('Z','+00:00'))>now]
else:
 schedule=json.loads(get('https://api-web.nhle.com/v1/schedule/'+date))
 fixtures=[g for day in schedule['gameWeek'] if day['date']==date for g in day['games'] if g['gameState'] in ('FUT','PRE') and datetime.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00'))>now]
if manifest:fixtures=[g for g in fixtures if g['id'] in {x['id'] for x in manifest['fixtures']}]
teams={}
for g in fixtures:
 for side in ('home','away'):
  t=g[side+'Team']['abbrev'];teams[t]=None
for row in d['data']:
 for side in ('home','away'):
  t=row.get(side+'TeamAbbreviation')
  if t in teams:teams[t]=row.get(side+'TeamSlug')
out={}
for t,slug in teams.items():
 try:
  assert slug,'team slug missing'
  url='https://www.dailyfaceoff.com/teams/'+slug+'/line-combinations'
  p,digest=props(url);c=p['combinations'];assert c['teamAbbreviation']==t
  roster=json.loads(get('https://api-web.nhle.com/v1/roster/'+t+'/current'))
  ids={}
  for group in ('forwards','defensemen','goalies'):
   for v in roster[group]:ids.setdefault(norm(v['firstName']['default']+' '+v['lastName']['default']),[]).append(v['id'])
  players=[]
  for v in c['players']:
   matches=ids.get(norm(v['name']),[])
   players.append({'name':v['name'],'provider_id':v['playerId'],'nhl_id':matches[0] if len(matches)==1 else None,'group_id':v.get('groupIdentifier'),'category_id':v.get('categoryIdentifier'),'group':v.get('groupName'),'category':v.get('categoryName'),'position':v.get('positionName'),'injury_raw':v.get('injuryStatus'),'game_time_decision_raw':v.get('gameTimeDecision')})
  out[t]={'state':'PROJECTED_SOURCE_UNVERIFIED','updated_at':c.get('updatedAt'),'source':url,'source_hash':digest,'players':players,'lines_structure':c['lines'],'matched':sum(x['nhl_id'] is not None for x in players)}
 except Exception as e:out[t]={'state':'RETRY_REQUIRED','error':str(e)}
r={'observed_at':now.isoformat(),'date':date,'fixtures':[g['id'] for g in fixtures],'teams':out,'scope':'provider projections; injury fields not independently confirmed; line structure not yet normalized'}
Path('lineup-extract.json').write_text(json.dumps(r))
print('RC4_LINEUP '+json.dumps({'date':date,'fixtures':r['fixtures'],'teams':{t:{'state':v['state'],'matched':v.get('matched'),'players':len(v.get('players',[])),'updated_at':v.get('updated_at'),'line_sample':str(v.get('lines_structure'))[:1800],'error':v.get('error')} for t,v in out.items()}}))

normalized={}
for t,v in out.items():
 if 'players' not in v:continue
 groups={}
 for key in ('f1','f2','f3','f4','d1','d2','d3','pp1','pp2','pk1','pk2'):
  members=[p for p in v['players'] if p['group_id']==key]
  expected=3 if key.startswith('f') else 2 if key.startswith('d') else 5 if key.startswith('pp') else 4
  ids=[p['nhl_id'] for p in members]
  ok=len(ids)==expected and None not in ids and len(set(ids))==expected
  groups[key]={'state':'PROJECTED' if ok else 'RETRY_REQUIRED','members':members,'expected':expected,'unit_key':sorted(ids) if ok else None}
 # A player in two even-strength groups is a source conflict, not two valid units.
 if os.environ.get('RC4_INTEGRATION_CANDIDATE')=='1':
  counts={}
  for k,g in groups.items():
   if k.startswith(('f','d')):
    for pid in g.get('unit_key') or []:counts[pid]=counts.get(pid,0)+1
  for k,g in groups.items():
   if k.startswith(('f','d')) and any(counts.get(pid,0)>1 for pid in g.get('unit_key') or []):
    g['state']='CONFLICT_DUPLICATE_EVEN_STRENGTH_PLAYER';g['unit_key']=None
 normalized[t]={'source':v['source'],'source_hash':v['source_hash'],'groups':groups,'updated_at':v['updated_at'],'unmatched':[p for p in v['players'] if p['nhl_id'] is None]}
Path('lineup-normalized.json').write_text(json.dumps({'observed_at':now.isoformat(),'teams':normalized,'fixtures':r['fixtures']}))
print('RC4_NORMALIZED '+json.dumps({t:{'groups':{k:{'state':g['state'],'names':[p['name'] for p in g['members']],'ids':g['unit_key']} for k,g in v['groups'].items()},'unmatched':[p['name'] for p in v['unmatched']]} for t,v in normalized.items()}))
