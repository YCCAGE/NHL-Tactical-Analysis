import datetime,json,sys
from pathlib import Path
from rc4_durable_store import immutable,verify
def utcnow():return datetime.datetime.now(datetime.timezone.utc)
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def seal(root,record):
 # Local test receipt is not proof of a remote pregame commit.
 assert record['state']=='TEST_ONLY'
 assert record['market']=='REGULATION_60MIN_3WAY'
 now=utcnow()
 assert dt(record['snapshot_observed_at'])<=now<dt(record['scheduled_start'])
 assert record['direction'] in ('HOME','AWAY','DRAW','NO_DIRECTION')
 assert record['first_direction'] in ('HOME','AWAY','DRAW','NO_DIRECTION')
 assert record['evidence'] and record['strongest_countercase'] and record['resolution']
 assert record['rules_revision'] and record['snapshot_ref']
 r=dict(record,sealed_at=now.isoformat(),receipt_scope='LOCAL_TEST_NOT_REMOTE_TIMESTAMP')
 return immutable(root,'predictions/test/'+str(record['game_id']),r)
def outcome(root,game_id,home,away,reg_home,reg_away,source):
 assert all(type(v)==int and v>=0 for v in (reg_home,reg_away))
 assert source
 direction='HOME' if reg_home>reg_away else 'AWAY' if reg_away>reg_home else 'DRAW'
 return immutable(root,'results/test/'+str(game_id),{'state':'TEST_ONLY','game_id':game_id,'home':home,'away':away,'reg_home':reg_home,'reg_away':reg_away,'direction':direction,'source':source})
def compare(root,prediction,result,review):
 p=verify(root,prediction);r=verify(root,result)
 assert p['state']==r['state']=='TEST_ONLY'
 assert all(p[k]==r[k] for k in ('game_id','home','away'))
 assert dt(p['sealed_at'])<dt(p['scheduled_start'])
 assert all(k in review for k in ('process_assessment','mechanism','evidence_gaps','improvement_candidate'))
 return immutable(root,'reviews/test/'+str(p['game_id']),{'state':'TEST_ONLY','prediction':prediction,'result':result,'direction_match':None if p['direction']=='NO_DIRECTION' else p['direction']==r['direction'],'review':review,'recorded_at':utcnow().isoformat()})
if __name__=='__main__':
 root=Path(sys.argv[1]);now=utcnow()
 p=seal(root,{'state':'TEST_ONLY','game_id':0,'home':'TEST_H','away':'TEST_A','market':'REGULATION_60MIN_3WAY','snapshot_observed_at':now.isoformat(),'scheduled_start':(now+datetime.timedelta(hours=1)).isoformat(),'direction':'HOME','first_direction':'AWAY','evidence':[{'state':'SYNTHETIC','reason':'test fixture only'}],'strongest_countercase':'synthetic opposing case','resolution':'synthetic change','rules_revision':'test','snapshot_ref':'synthetic'})
 r=outcome(root,0,'TEST_H','TEST_A',2,2,'SYNTHETIC TEST ONLY')
 v=compare(root,p,r,{'process_assessment':'UNASSESSED_SYNTHETIC','mechanism':'test','evidence_gaps':[],'improvement_candidate':None})
 assert verify(root,v)['direction_match'] is False and verify(root,r)['direction']=='DRAW'
 assert verify(root,p)['first_direction']=='AWAY'
 assert len(list(root.glob('data/predictions/test/0/*.json')))==1
 print('RC4_REVIEW_LEDGER '+json.dumps({'prediction':p,'result':r,'review':v,'regulation_draw':'PASS','immutability':'PASS','scope':'SYNTHETIC_ONLY'}))
