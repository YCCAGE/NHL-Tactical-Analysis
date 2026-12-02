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
d,_=props('https://www.dailyfaceoff.com/starting-goalies/'+date)
schedule=json.loads(get('https://api-web.nhle.com/v1/schedule/'+date))
fixtures=[g for day in schedule['gameWeek'] if day['date']==date for g in day['games'] if g['gameState'] in ('FUT','PRE') and datetime.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00'))>now]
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
   players.append({'name':v['name'],'provider_id':v['playerId'],'nhl_id':matches[0] if len(matches)==1 else None,'group':v.get('groupName'),'category':v.get('categoryName'),'position':v.get('positionName'),'injury_raw':v.get('injuryStatus'),'game_time_decision_raw':v.get('gameTimeDecision')})
  out[t]={'state':'PROJECTED_SOURCE_UNVERIFIED','updated_at':c.get('updatedAt'),'source':url,'source_hash':digest,'players':players,'lines_structure':c['lines'],'matched':sum(x['nhl_id'] is not None for x in players)}
 except Exception as e:out[t]={'state':'RETRY_REQUIRED','error':str(e)}
r={'observed_at':now.isoformat(),'date':date,'fixtures':[g['id'] for g in fixtures],'teams':out,'scope':'provider projections; injury fields not independently confirmed; line structure not yet normalized'}
Path('lineup-extract.json').write_text(json.dumps(r))
print('RC4_LINEUP '+json.dumps({'date':date,'fixtures':r['fixtures'],'teams':{t:{'state':v['state'],'matched':v.get('matched'),'players':len(v.get('players',[])),'updated_at':v.get('updated_at'),'line_sample':str(v.get('lines_structure'))[:1800],'error':v.get('error')} for t,v in out.items()}}))
