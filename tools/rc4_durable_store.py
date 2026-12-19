import hashlib,json,os,sys,datetime
from pathlib import Path
def canonical(obj):
 return (json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8')
def digest(b):return hashlib.sha256(b).hexdigest()
def atomic(path,b):
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_name(path.name+'.tmp')
 tmp.write_bytes(b);os.replace(tmp,path)
 assert path.read_bytes()==b
def immutable(root,folder,obj):
 b=canonical(obj);sha=digest(b);rel=f'data/{folder}/{sha}.json';p=root/rel
 if p.exists():
  assert p.read_bytes()==b,'immutable record conflict'
 else:atomic(p,b)
 return {'path':rel,'sha256':sha,'bytes':len(b)}
def verify(root,entry):
 p=root/entry['path'];assert p.resolve().is_relative_to(root.resolve())
 b=p.read_bytes();assert len(b)==entry['bytes'] and digest(b)==entry['sha256']
 return json.loads(b)
def publish_test(root,packet):
 assert packet['state']=='TEST_ONLY','production publication not enabled'
 entry=immutable(root,'snapshots/test',packet)
 index=root/'data/index.json'
 current=json.loads(index.read_text()) if index.exists() else {'schema':1,'latest_live':None}
 assert current.get('latest_live') is None,'test must not overwrite live index'
 current['state']='TEST_ONLY'
 current['latest_test']=entry
 atomic(index,canonical(current))
 assert verify(root,entry)==packet
 return entry
if __name__=='__main__':
 root=Path(sys.argv[1]);packet=json.loads(Path(sys.argv[2]).read_text())
 first=publish_test(root,packet)
 second=publish_test(root,packet);assert first==second
 revised=dict(packet,test_revision='synthetic correction for retention verification')
 third=publish_test(root,revised);assert third!=first and verify(root,first)==packet
 # restore the genuine test snapshot as the latest pointer, keep both immutable versions
 publish_test(root,packet)
 print('RC4_DURABLE_TEST '+json.dumps({'first':first,'revision':third,'dedup':'PASS','old_version':'PASS','readback':'PASS','live_publication':'DISABLED'}))
