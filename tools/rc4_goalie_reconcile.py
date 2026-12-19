import json,collections,concurrent.futures
from pathlib import Path
exec(Path('tools/rc4_units.py').read_text().split('games=json.loads')[0])
r=json.loads(Path('verification/pregame/2026-12-01-goalie-check.json').read_text())
def check(row):
 p=json.loads(get(f"https://api-web.nhle.com/v1/gamecenter/{row['game']}/play-by-play"))
 events=[e for e in p['plays'] if e.get('periodDescriptor',{}).get('periodType')!='SO' and str(e.get('details',{}).get('goalieInNetId'))==row['id']]
 goals=sum(e['typeDescKey']=='goal' for e in events)
 shots=sum(e['typeDescKey'] in ('goal','shot-on-goal') for e in events)
 return dict(row,pbp_goals=goals,pbp_shots=shots,pbp_box_match=goals==row['official_ga'] and shots==row['official_shots'],pbp_mp_match=goals==row['source_goal_count'] and shots==row['source_shots'])
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 rows=list(pool.map(check,[x for x in r['rows'] if x['coverage']=='REVIEW_REQUIRED']))
report={'rows':rows,'scope':'independent official event check; unresolved remain conflicts'}
Path('goalie-reconcile.json').write_text(json.dumps(report))
print('RC4_RECONCILE '+json.dumps(report))
