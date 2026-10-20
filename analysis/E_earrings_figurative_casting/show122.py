import json,sys
d=json.load(open(sys.argv[1]))
print(d['bounds'], d['model_faces'], d['model_vol'])
for r in d['supports']:
    dp=[x for x in r['d_profile'] if x]
    if max(dp)>1.3 or r['zmin']>1:
        print(r['vol'], 'len',r['length'],'tilt',r['tilt_from_z'],'lo',r['end_lo'],'hi',r['end_hi'],'touch',r['touch_pts'],'fin',r['frac_inside'],'z',r['zmin'],r['zmax'], 'prof',r['d_profile'])
