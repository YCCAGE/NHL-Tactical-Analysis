import sqlite3,json,hashlib,datetime,urllib.request,time
from pathlib import Path
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def put(db,kind,key,payload,source,observed):
 body=canonical(payload); digest=hashlib.sha256(body.encode()).hexdigest()
 db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?,?,?,?)',(kind,key,source,digest,observed,body))
 db.execute('INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?)',(kind,key,source,digest,observed))
def init(db):
 db.executescript('CREATE TABLE IF NOT EXISTS versions(kind TEXT,key TEXT,source TEXT,digest TEXT,first_seen TEXT,body TEXT,PRIMARY KEY(kind,key,source,digest));CREATE TABLE IF NOT EXISTS observations(kind TEXT,key TEXT,source TEXT,digest TEXT,observed TEXT,PRIMARY KEY(kind,key,source,digest,observed));')
def count(db,table):return db.execute('SELECT count(*) FROM '+table).fetchone()[0]
# Synthetic correction test is isolated from real data.
test=sqlite3.connect(':memory:');init(test)
put(test,'test','1',{'value':1},'synthetic','t1')
put(test,'test','1',{'value':1},'synthetic','t1')
assert count(test,'versions')==1 and count(test,'observations')==1
put(test,'test','1',{'value':2},'synthetic','t2')
assert count(test,'versions')==2
assert test.execute("SELECT body FROM versions WHERE first_seen='t1'").fetchone()[0]=='{"value":1}'
url='https://api-web.nhle.com/v1/schedule/'+datetime.datetime.now(datetime.timezone.utc).date().isoformat()
for i in range(3):
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RC4 personal research'}),timeout=30) as f: raw=f.read(2000001)
  assert len(raw)<=2000000
  break
 except Exception:
  if i==2:raise
  time.sleep(2)
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
games=[g for d in json.loads(raw)['gameWeek'] for g in d['games']]
assert games and len({g['id'] for g in games})==len(games)
db=sqlite3.connect('archive.sqlite');init(db)
for repeat in range(2):
 for g in games:
  put(db,'schedule',str(g['id']),{'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'start':g['startTimeUTC'],'state':g['gameState']},url,now)
 db.commit()
 assert count(db,'versions')==len(games) and count(db,'observations')==len(games)
assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
db.close()
report={'real_games':len(games),'duplicate_replay':'PASS','synthetic_correction_preservation':'PASS','integrity':'PASS','sqlite_bytes':Path('archive.sqlite').stat().st_size,'raw_bytes':len(raw),'source_sha256':hashlib.sha256(raw).hexdigest(),'scope':'fresh runner database; cross-run persistence not tested'}
Path('archive-report.json').write_text(canonical(report))
print('RC4_ARCHIVE '+canonical(report))
