import json,datetime,urllib.request,time,hashlib
from pathlib import Path
from html.parser import HTMLParser
class Page(HTMLParser):
 def __init__(self):super().__init__();self.parts=[]
 def handle_data(self,d):
  if d.strip():self.parts.append(d.strip())
sources={'nhl_schedule':'https://api-web.nhle.com/v1/schedule/now','daily_faceoff':'https://www.dailyfaceoff.com/starting-goalies','daily_faceoff_lineups':'https://www.dailyfaceoff.com/teams','nhl_injuries':'https://www.nhl.com/news/topic/injury'}
out={}
for name,url in sources.items():
 attempts=[]
 for delay in (0,2,5):
  time.sleep(delay)
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 RC4 research'}),timeout=25) as r:
    b=r.read(5000001);assert 0<len(b)<=5000000
    if name=='nhl_schedule':
     d=json.loads(b);assert isinstance(d.get('gameWeek'),list)
     detail={'games':sum(len(x.get('games',[])) for x in d['gameWeek'])}
    else:
     p=Page();p.feed(b.decode('utf-8',errors='replace'))
     detail={'text_chars':sum(map(len,p.parts)),'title_or_text_sample':' '.join(p.parts)[:180]}
    out[name]={'state':'ACCESSIBLE_UNPARSED' if name!='nhl_schedule' else 'VERIFIED_SCHEMA','url':url,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'detail':detail,'attempt_errors':attempts};break
  except Exception as e:attempts.append(str(e))
 else:out[name]={'state':'RETRY_REQUIRED','url':url,'attempt_errors':attempts}
report={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':out,'scope':'live source access only; no historical lineup reconstruction or verified player availability'}
Path('availability-probe.json').write_text(json.dumps(report))
print('RC4_AVAILABILITY '+json.dumps(report))
