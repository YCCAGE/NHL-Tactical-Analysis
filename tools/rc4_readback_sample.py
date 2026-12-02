import urllib.request,json,datetime,hashlib
from pathlib import Path
url='https://api-web.nhle.com/v1/schedule/'+datetime.datetime.now(datetime.timezone.utc).date().isoformat()
import time
for attempt in range(3):
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research'}),timeout=30) as f: raw=f.read(2000001)
        assert len(raw)<=2000000
        break
    except Exception as e:
        print('attempt',attempt+1,str(e))
        if attempt==2: raise
        time.sleep(2)
data=json.loads(raw)
games=[g for d in data['gameWeek'] for g in d['games']]
assert games
g=next(g for g in games if g['gameState'] in ('FUT','PRE'))
report={'source':url,'fetched_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':hashlib.sha256(raw).hexdigest(),'game':{'id':g['id'],'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC'],'state':g['gameState']},'scope':'single official schedule factual sample; no MoneyPuck redistribution'}
assert report['game']['home']!=report['game']['away']
p=Path('sample.json');p.write_text(json.dumps(report,sort_keys=True));assert json.loads(p.read_text())==report
assert p.stat().st_size <= 4096
print('RC4_SAMPLE '+p.read_text())
