import csv,json,io,urllib.request,hashlib,time,datetime,concurrent.futures
from pathlib import Path
base='https://moneypuck.com/moneypuck/playerData/seasonSummary/2026/regular/'
urls={k:base+k+'.csv' for k in ['teams','teams_10','lines','goalies','skaters','goalies_10']}
urls['schedule']='https://api-web.nhle.com/v1/schedule/'+datetime.datetime.now(datetime.timezone.utc).date().isoformat()
root=Path('raw');root.mkdir(exist_ok=True)
def collect(item):
 k,url=item;errors=[]
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research'}),timeout=25) as f:
    b=f.read(25000001);modified=f.headers.get('Last-Modified')
   if len(b)>25000000:raise ValueError('oversize')
   p=root/(k+'.raw');p.write_bytes(b);assert p.read_bytes()==b
   if k=='schedule':
    days=json.loads(b)['gameWeek'];games=[{'id':g['id'],'start':g['startTimeUTC'],'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'state':g['gameState']} for d in days for g in d['games']]
    assert games
    detail={'games':games}
   else:
    rows=list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))));assert rows and 'situation' in rows[0]
    assert all(r['season']=='2026' for r in rows)
    five=[r for r in rows if r['situation']=='5on5'];assert five
    detail={'rows':len(rows),'five_on_five_rows':len(five),'columns':list(rows[0]),'situations':sorted({r['situation'] for r in rows})}
    if k in ('teams','teams_10'):
     assert len(five)==32
     vals=[100*float(r['xGoalsFor'])/(float(r['xGoalsFor'])+float(r['xGoalsAgainst'])) for r in five]
     detail['computed_xgf_pct_count']=len(vals)
   return k,{'status':'COLLECTED','url':url,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'modified':modified,'fetched_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'errors':errors,**detail}
  except Exception as e:errors.append(str(e));time.sleep(2)
 return k,{'status':'RETRY_REQUIRED','url':url,'errors':errors}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: results=dict(pool.map(collect,urls.items()))
report={'sources':results,'attribution':'MoneyPuck.com; NHL','scope':'runner-local raw data; schema and coverage report only','not_implemented':['actual shared shift validation','goalie last three starts','injuries','regulation lead distribution','alternative sources','pregame cutoff']}
Path('collection.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
if any(v['status']!='COLLECTED' for k,v in results.items() if k!='goalies_10'):raise SystemExit(1)
