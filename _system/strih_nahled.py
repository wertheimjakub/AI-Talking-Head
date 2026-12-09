"""python strih_nahled.py <plan.json> - rychly nahled samotneho strihu (bez grafiky a masky) -> vystup/strih_nahled.mp4, trva par vterin"""
import sys,os,json,subprocess as sp
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from cesty import utf8; utf8()
pf=os.path.abspath(sys.argv[1]); root=os.path.dirname(pf); plan=json.load(open(pf,encoding='utf-8')); K=plan['klipy']
R=lambda p:p if os.path.isabs(p) else os.path.join(root,p); vs=sorted({R(k['soubor']) for k in K}); fc=[]
for i,k in enumerate(K):
    j=vs.index(R(k['soubor'])); n=round((k['do']-k['od'])*25)/25
    fc+=[f"[{j}:v]trim={k['od']}:{k['od']+n},setpts=PTS-STARTPTS,scale=1080:1920,fps=25[v{i}]",f"[{j}:a]atrim={k['od']}:{k['od']+n},asetpts=PTS-STARTPTS[a{i}]"]
fc.append(''.join(f'[v{i}][a{i}]' for i in range(len(K)))+f'concat=n={len(K)}:v=1:a=1[v][a]')
o=os.path.join(root,plan.get('vystup','vystup')); os.makedirs(o,exist_ok=True); o+='/strih_nahled.mp4'
sp.run(['ffmpeg','-v','error','-y',*sum((['-i',v] for v in vs),[]),'-filter_complex',';'.join(fc),'-map','[v]','-map','[a]','-c:v','libx264','-crf','20','-preset','veryfast','-c:a','aac','-b:a','192k','-movflags','+faststart',o],check=True)
print(o)
