import json,urllib.request,time,datetime,hashlib,re
from html.parser import HTMLParser
from pathlib import Path
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.scripts=[];self.links=[];self.active=False;self.buf=''
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='script' and (a.get('id')=='__NEXT_DATA__' or a.get('type')=='application/json'):self.active=True;self.buf=''
  if tag=='a' and a.get('href'):self.links.append(a['href'])
 def handle_data(self,d):
  if self.active:self.buf+=d
 def handle_endtag(self,tag):
  if tag=='script' and self.active:
   self.scripts.append(self.buf);self.active=False
def get(url):
 for delay in (0,2,5):
  time.sleep(delay)
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 RC4 research'}),timeout=25) as r:
    b=r.read(5000001);assert 0<len(b)<=5000000;return b
  except Exception as e:last=str(e)
 raise RuntimeError(last)
def inspect(url):
 b=get(url);p=Parser();p.feed(b.decode('utf8','replace'));matches=[]
 def walk(v,path):
  if isinstance(v,dict):
   keys=list(v)
   if any(re.search('goalie|lineup|injur|player|confirm',k,re.I) for k in keys):
    matches.append({'path':path,'keys':keys[:40]})
   for k,x in v.items():walk(x,path+'.'+k)
  elif isinstance(v,list):
   for i,x in enumerate(v[:2]):walk(x,path+'[]')
 for s in p.scripts:
  try:walk(json.loads(s),'$')
  except ValueError:pass
 return {'state':'SCHEMA_DISCOVERED' if matches else 'ACCESSIBLE_UNPARSED','sha256':hashlib.sha256(b).hexdigest(),'schemas':matches[:80],'links':sorted(set(x for x in p.links if re.search('line-combinations|lineup-projection|starting-goalies|injur',x,re.I)))[:60]}
urls={'goalies':'https://www.dailyfaceoff.com/starting-goalies','teams':'https://www.dailyfaceoff.com/teams','official':'https://www.nhl.com/news/nhl-lineup-projections-2026-27-season','injury':'https://www.nhl.com/news/topic/injury'}
out={}
for k,u in urls.items():
 try:out[k]=inspect(u)
 except Exception as e:out[k]={'state':'RETRY_REQUIRED','error':str(e)}
r={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':out,'scope':'schema discovery only; no player facts verified'}
Path('availability-schema.json').write_text(json.dumps(r))
print('RC4_AVAIL_SCHEMA '+json.dumps(r))
