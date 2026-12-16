import json
from pathlib import Path
from rc4_fast_join import join
h={'games':[{'id':1,'status':'DERIVED','units':[{'kind':'F','team_abbrev':'A','players':[1,2,3],'toi_seconds':100,'xgf':1,'xga':.5}]},{'id':2,'status':'DERIVED','units':[{'kind':'F','team_abbrev':'A','players':[1,2,3],'toi_seconds':900,'xgf':9,'xga':0}]},{'id':3,'status':'DERIVED','units':[{'kind':'F','team_abbrev':'B','players':[1,2,3],'toi_seconds':500,'xgf':5,'xga':0}]}]}
l={'teams':{'A':{'groups':{'f1':{'unit_key':[1,2,3]}}}}}
r=join(l,h,{'A':[1]})['A']['f1']
assert r['toi_seconds']==100 and r['game_ids']==[1] and r['xgf']==1 and len(r['per_game'])==1
print('RC4_RECENT_SCOPE PASS')
