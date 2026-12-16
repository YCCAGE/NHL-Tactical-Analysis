import urllib.request,json,csv,io,hashlib,datetime,time
from pathlib import Path
root=Path('snapshot');root.mkdir(exist_ok=True)
sources={'schedule':'https://api-web.nhle.com/v1/schedule/2026-12-02','teams':'https://moneypuck.com/moneypuck/playerData/seasonSummary/2026/regular/teams.csv'}
manifest={}; derived=[]
for name,url in sources.items():
 attempts=[]
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research/1.0'}),timeout=30) as f:
    raw=f.read(10000001); modified=f.headers.get('Last-Modified')
   if len(raw)>10000000: raise ValueError('oversize')
   if name=='teams':
    rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    assert rows and all(r['season']=='2026' for r in rows)
    selected=[r for r in rows if r['situation']=='5on5']
    assert len(selected)==32 and len({r['team'] for r in selected})==32
    for r in selected:
     a,b=float(r['xGoalsFor']),float(r['xGoalsAgainst'])
     assert a>=0 and b>=0 and a+b>0
     derived.append({'team':r['team'],'xGF':a,'xGA':b,'xGF_pct':100*a/(a+b)})
   else:
    obj=json.loads(raw);rows=obj['gameWeek'];assert rows
   p=root/(name+'.raw');p.write_bytes(raw)
   digest=hashlib.sha256(raw).hexdigest()
   assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
   manifest[name]={'status':'VERIFIED_LOCAL','url':url,'sha256':digest,'bytes':len(raw),'records':len(rows),'last_modified':modified,'fetched_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'attempts':attempts}
   break
  except Exception as e:
   attempts.append(str(e));time.sleep(2)
 else: manifest[name]={'status':'RETRY_REQUIRED','url':url,'attempts':attempts}
report={'sources':manifest,'derived_count':len(derived),'formula':'100*xGoalsFor/(xGoalsFor+xGoalsAgainst)','attribution':'MoneyPuck.com','note':'Raw data and team values retained only on runner; no redistribution. This is a storage integrity test, not a pregame snapshot.'}
Path('verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
assert all(x['status']=='VERIFIED_LOCAL' for x in manifest.values())
