import urllib.request,json,datetime,hashlib
from pathlib import Path
url='https://api-web.nhle.com/v1/schedule/'+datetime.datetime.now(datetime.timezone.utc).date().isoformat()
with urllib.request.urlopen(url,timeout=30) as f: raw=f.read()
data=json.loads(raw)
games=[g for d in data['gameWeek'] for g in d['games']]
assert games
g=next(g for g in games if g['gameState'] in ('FUT','PRE'))
report={'source':url,'fetched_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':hashlib.sha256(raw).hexdigest(),'game':{'id':g['id'],'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC'],'state':g['gameState']},'scope':'single official schedule factual sample; no MoneyPuck redistribution'}
assert report['game']['home']!=report['game']['away']
p=Path('sample.json');p.write_text(json.dumps(report,sort_keys=True));assert json.loads(p.read_text())==report
print('RC4_SAMPLE '+p.read_text())
