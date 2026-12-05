import json,urllib.request,time,collections,itertools,hashlib
from pathlib import Path
def get(url,cap=20000000):
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research'}),timeout=40) as f:b=f.read(cap+1)
   assert len(b)<=cap
   return b
  except Exception:
   if i==2:raise
   time.sleep(2)
def sec(s):
 a,b=map(int,s.split(':'));return a*60+b
games=json.loads(Path('verification/postgame/2026-12-01.json').read_text())['games']
out=[]
for g in games:
 id=g['id'];r={'id':id}
 try:
  box=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{id}/boxscore'))
  shifts=json.loads(get(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={id}'))['data']
  pos={};names={};teams=[]
  for side in ('homeTeam','awayTeam'):
   team=box[side]['id'];teams.append(team)
   for group,players in box['playerByGameStats'][side].items():
    for p in players:
     key=(team,p['playerId']);pos[key]=group;names[key]=p['name']['default']
  ice=collections.defaultdict(set)
  for p in shifts:
   k=(p.get('teamId'),p.get('playerId'))
   if k not in pos or p.get('period') not in (1,2,3) or not p.get('startTime') or not p.get('endTime'):continue
   a,b=sec(p['startTime']),sec(p['endTime'])
   if 0<=a<b<=1200:
    for t in range(a,b):ice[(k[0],p['period'],t)].add(k[1])
  counts=collections.Counter();coverage=0
  for period in (1,2,3):
   for t in range(1200):
    units=[ice[(team,period,t)] for team in teams]
    if not all(len(u)==6 and sum(pos[(team,p)]=='goalies' for p in u)==1 for team,u in zip(teams,units)):continue
    coverage+=1
    for team,u in zip(teams,units):
     fw=tuple(sorted(p for p in u if pos[(team,p)]=='forwards'));df=tuple(sorted(p for p in u if pos[(team,p)]=='defense'))
     if len(fw)==3:counts[(team,'forward',fw)]+=1
     if len(df)==2:counts[(team,'defense',df)]+=1
  assert coverage>0
  r.update(coverage_seconds=coverage,units=[{'team':k[0],'type':k[1],'ids':k[2],'names':[names[(k[0],p)] for p in k[2]],'seconds':v} for k,v in counts.most_common()])
 except Exception as e:r['error']=str(e)
 out.append(r)
# Only probe the published download, do not publish licensed raw data or xG values.
mp={'credit':'MoneyPuck.com','url':'https://peter-tanner.com/moneypuck/downloads/shots_2026.zip'}
try:
 import zipfile,io,csv
 b=get(mp['url'],60000000)
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  files=[n for n in z.namelist() if n.endswith('.csv')];assert len(files)==1
  assert z.getinfo(files[0]).file_size<=250000000
  with z.open(files[0]) as f:
   reader=csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
   assert {'game_id','xGoal'}<=set(reader.fieldnames)
   counts=collections.Counter()
   for row in reader:
    gid=str(row['game_id'])
    for g in games:
     if gid in (str(g['id']),str(g['id'])[-5:]):
      float(row['xGoal']);counts[str(g['id'])]+=1
   mp.update(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),matching_rows=dict(counts),columns=reader.fieldnames)
except Exception as e:mp['error']=str(e)
report={'games':out,'moneypuck_probe':mp,'limitations':'shift-derived 5 skaters and goalie each side; transition seconds excluded; not official line TOI'}
Path('units.json').write_text(json.dumps(report,separators=(',',':')))
print('RC4_UNITS '+Path('units.json').read_text())
assert all('error' not in r for r in out)
