import urllib.request, json, csv, io, datetime, concurrent.futures
from pathlib import Path
now = datetime.datetime.now(datetime.timezone.utc)
base = 'https://api-web.nhle.com/v1/'
mp = 'https://moneypuck.com/moneypuck/playerData/seasonSummary/2026/regular/'
targets = {
 'nhl_schedule': (base+'schedule/2026-11-30','json','gameWeek'),
 'nhl_score': (base+'score/2026-11-30','json','games'),
 'nhl_box': (base+'gamecenter/2026020430/boxscore','json','playerByGameStats'),
 'nhl_pbp': (base+'gamecenter/2026020430/play-by-play','json','plays'),
 'nhl_shift': ('https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=2026020430','json','data'),
 'espn': ('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261130','json','events'),
 **{'mp_'+x:(mp+x+'.csv','csv','situation') for x in ['teams','lines','goalies','skaters','teams_10']}
}
def probe(item):
 name,(url,kind,key)=item
 r={'name':name,'url':url,'fetched_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research source check/1.0'}),timeout=30) as f:
   raw=f.read(15_000_001)
   r.update(http=f.status,bytes=len(raw),last_modified=f.headers.get('Last-Modified'),content_type=f.headers.get('Content-Type'))
  if len(raw)>15_000_000: raise ValueError('size limit')
  if kind=='json':
   d=json.loads(raw); v=d[key]; r.update(keys=list(d),records=len(v),valid=bool(v))
  else:
   rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))); rows=list(rd); r.update(columns=rd.fieldnames,records=len(rows),seasons=sorted({x.get('season','') for x in rows}),valid=bool(rows) and key in rd.fieldnames)
 except Exception as e: r.update(valid=False,error=str(e))
 return r
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex: results=list(ex.map(probe,targets.items()))
out={'started_at':now.isoformat(),'results':results,'note':'MoneyPuck.com attribution; no raw records redistributed. Access/schema check only; freshness and historical cutoff not certified.'}
Path('probe.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
