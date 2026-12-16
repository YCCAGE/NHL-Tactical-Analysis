import json,collections,concurrent.futures
from pathlib import Path
exec(Path('tools/rc4_historical_cutoff.py').read_text().split('b=get(')[0])
teams=sorted({g[k] for g in fixtures for k in ('home','away')})
wanted=set()
for t in teams:
 seq=sorted((i for i,g in history.items() if t in (g['home'],g['away'])),key=lambda i:history[i]['start'])
 wanted.update(seq[-5:])
def check(i):
 b=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/boxscore'))
 s=json.loads(get(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={i}'))['data']
 p=json.loads(get(f'https://api-web.nhle.com/v1/gamecenter/{i}/play-by-play'))
 return {'game':i,'shift_rows':len(s),'events':len(p['plays']),'roster_groups':{side:{k:len(v) for k,v in b['playerByGameStats'][side].items()} for side in ('homeTeam','awayTeam')}}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(check,sorted(wanted)))
assert all(r['shift_rows']>0 and r['events']>0 for r in rows)
report={'games':rows,'scope':'historical line input availability only'}
Path('historical-lines.json').write_text(json.dumps(report))
print('RC4_HIST_LINES '+json.dumps(report))
