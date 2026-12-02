import sqlite3,json,hashlib
from pathlib import Path
p=Path('archive.sqlite')
assert p.exists()
db=sqlite3.connect(p)
before=db.execute('SELECT * FROM versions ORDER BY kind,key,source,digest').fetchall()
assert before
obs=db.execute('SELECT count(*) FROM observations').fetchone()[0]
for kind,key,source,digest,seen,body in before:
 assert hashlib.sha256(body.encode()).hexdigest()==digest
 db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?,?,?,?)',(kind,key,source,digest,seen,body))
 db.execute('INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?)',(kind,key,source,digest,seen))
assert db.execute('SELECT count(*) FROM observations').fetchone()[0]==obs
# Add a separately labelled synthetic record to test append across jobs.
body='{"test":true}';digest=hashlib.sha256(body.encode()).hexdigest()
db.execute('INSERT INTO versions VALUES (?,?,?,?,?,?)',('synthetic_test','cross_job','test',digest,'test',body))
db.commit()
assert db.execute("SELECT * FROM versions WHERE kind!='synthetic_test' ORDER BY kind,key,source,digest").fetchall()==before
assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
db.close()
print('RC4_CROSS_JOB '+json.dumps({'restored_real_records':len(before),'duplicate_replay':'PASS','prior_records_preserved':'PASS','synthetic_append':'PASS','bytes':p.stat().st_size}))
