import json,urllib.request,time,hashlib,collections
from pathlib import Path
def get(url):
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research'}),timeout=30) as f:b=f.read(20000001)
   assert len(b)<=20000000
   return json.loads(b),hashlib.sha256(b).hexdigest()
  except Exception:
   if i==2:raise
   time.sleep(2)
def sec(s):
 m,s=map(int,s.split(':'));return m*60+s
games=json.loads(Path('verification/postgame/2026-12-01.json').read_text())['games']
out=[]
for g in games:
 id=g['id'];r={'id':id,'errors':{}}
 for name,url in [('box',f'https://api-web.nhle.com/v1/gamecenter/{id}/boxscore'),('pbp',f'https://api-web.nhle.com/v1/gamecenter/{id}/play-by-play'),('shifts',f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={id}')]:
  try:
   x,h=get(url)
   if name=='box':
    stats=x['playerByGameStats'];r['goalies']={side:[{k:p.get(k) for k in ('playerId','name','starter','toi','shotsAgainst','saves','goalsAgainst','savePctg')} for p in stats[side]['goalies']] for side in ('homeTeam','awayTeam')}
   elif name=='pbp':
    counts=collections.Counter()
    for p in x['plays']:
     if p['periodDescriptor']['number']<=3 and p.get('situationCode')=='1551' and p.get('typeDescKey') in ('shot-on-goal','goal','missed-shot','blocked-shot'):
      counts[(str(p.get('details',{}).get('eventOwnerTeamId')),p['typeDescKey'])]+=1
    r['five_on_five_events']=[{'owner':k[0],'type':k[1],'count':v} for k,v in sorted(counts.items())]
   else:
    rows=x['data'];assert rows
    # Shared on-ice time for forward trios is not inferred without position and strength validation.
    valid=[p for p in rows if p.get('playerId') and p.get('startTime') and p.get('endTime') and p.get('period') in (1,2,3)]
    r['shift_rows']=len(rows);r['valid_regulation_shift_rows']=len(valid)
    ice=collections.defaultdict(set)
    for p in valid:
     a,b=sec(p['startTime']),sec(p['endTime'])
     if 0<=a<b<=1200:
      for t in range(a,b):ice[(p['teamId'],p['period'],t)].add(p['playerId'])
    pairs=collections.Counter()
    import itertools
    for (team,period,t),players in ice.items():
     for pair in itertools.combinations(sorted(players),2):pairs[(team,*pair)]+=1
    r['shared_all_strength_pairs']=[{'team':k[0],'players':list(k[1:]),'seconds':v} for k,v in pairs.most_common(30)]
   r[name+'_sha256']=h
  except Exception as e:r['errors'][name]=str(e)
 out.append(r)
report={'games':out,'limitations':['xG not collected','shared pairs are all-strength, not verified forward lines','blocked shot ownership not normalized','goalie starter field may be absent']}
Path('tactical.json').write_text(json.dumps(report,separators=(',',':')))
print('RC4_TACTICAL '+Path('tactical.json').read_text())
assert all(not r['errors'] for r in out)
