"""python priprav.py <slozka projektu> [jazyk] - prepis vsech klipu se zpresnenymi casy -> .cache/prepis.json a vypis pro hruby strih"""
import sys,os,json,glob,re,subprocess as sp
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from cesty import PY,HERE,utf8; utf8()
P=os.path.abspath(sys.argv[1]); JAZ=sys.argv[2] if len(sys.argv)>2 else 'cs'; C=P+'/.cache'; os.makedirs(C,exist_ok=True); out={}
for f in sorted(x for x in glob.glob(P+'/raw footage/*') if x.lower().endswith(('.mp4','.mov','.mxf'))):
    n=os.path.splitext(os.path.basename(f))[0]; w=f'{C}/{n}.wav'; j=f'{C}/{n}.json'
    v=json.loads(sp.run(['ffprobe','-v','error','-of','json','-show_entries','stream=codec_type,width,height,r_frame_rate:stream_side_data=rotation:format=duration',f],capture_output=True,text=True,encoding='utf-8',check=True).stdout)
    s=next(x for x in v['streams'] if x.get('codec_type')=='video'); r=abs(int(next((d['rotation'] for d in s.get('side_data_list',[]) if 'rotation' in d),0))); a,b=(s['height'],s['width']) if r in(90,270) else (s['width'],s['height'])
    print(f"\n=== {n}  {float(v['format']['duration']):.1f}s {a}x{b} {s['r_frame_rate']}"+('' if b>a else '  !! NENI NA VYSKU'))
    if not any(x.get('codec_type')=='audio' for x in v['streams']): print('  bez zvuku (b-roll?)'); out[n]=dict(soubor=os.path.relpath(f,P),slova=[]); continue
    if not os.path.exists(j):
        sp.run(['ffmpeg','-v','error','-y','-i',f,'-vn','-ac','1','-ar','16000',w],check=True); print('  prepisuji...',flush=True); sp.run([PY,HERE+'/prepis.py',w,j,JAZ],check=True,stdout=sp.DEVNULL)
    W=json.load(open(j,encoding='utf-8')); e=sp.run(['ffmpeg','-hide_banner','-i',f,'-vn','-af','highpass=f=100,silencedetect=n=-38dB:d=0.12','-f','null','-'],capture_output=True,text=True,encoding='utf-8',errors='replace').stderr
    sil=list(zip([float(x) for x in re.findall(r'silence_start: (-?[\d.]+)',e)],[float(x) for x in re.findall(r'silence_end: ([\d.]+)',e)]))
    for x in W:  # Whisper byva napred: zacatek slova v tichu posunout na konec ticha
        for a0,b0 in sil:
            if a0-.02<=x['s']<b0 and b0<x['e']+.15: x['s']=round(b0,3); x['e']=max(x['e'],x['s']+.08)
    line=[]
    for i,x in enumerate(W):
        line.append(f"{x['w']}[{x['s']:.2f}{'?' if x['p']<.6 else ''}]")
        if i+1==len(W) or W[i+1]['s']-x['e']>.35: print(' ',' '.join(line),f"-{x['e']:.2f}",f"  (pauza {W[i+1]['s']-x['e']:.1f}s)" if i+1<len(W) else ''); line=[]
    out[n]=dict(soubor=os.path.relpath(f,P),slova=W)
json.dump(out,open(C+'/prepis.json','w',encoding='utf-8'),ensure_ascii=False)
