# every paper of the owl from the SIGNED files: packs, sheet, close-ups. run after signing
import sys,glob,pickle,shutil,dataclasses,os; R='/home/user/jewelrycad-hybrid'; S='/tmp/claude-0/s/018418017433/scratchpad/'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as b,traced,trimesh,numpy as np; from pathlib import Path; from PIL import Image; from bench import judging,look,finish
D=R+'/agent/pieces/met238030/'; J=D+'judge/'; PH=S+'photos/DP-12990-011.jpg'; photo=Image.open(PH).convert('RGB')
for w,v in (('light','lightweight'),):
    p=pickle.load(open(S+f'owl2/full_{w}.pkl','rb')); stl=glob.glob(f'{R}/data/proof/signed/met238030/{v}/*.stl')[0]; t=trimesh.load(stl)
    print(v,'signed',round(t.volume*.0155,3),'g, my build',round(p.metal.volume*.0155,3),t.is_watertight,t.body_count,flush=True); del t
    o=S+f'pack/owl3_{v}'; judging.pack(PH,p,o,size=1200,written=stl)
    for f in (('A','B','C') if w=='standard' else ('B',)): shutil.copy(f'{o}/{f}.jpg',J+(f if w=='standard' else 'B_light')+'.jpg')
    shutil.copy(f'{R}/data/proof/signed/met238030/{v}/met238030_spec.pdf',J+f'spec_{v}.pdf')
