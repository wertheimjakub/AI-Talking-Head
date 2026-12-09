"""python prepis.py <audio.wav> <vystup.json> [jazyk] - prepis po slovech (faster-whisper): [{w, s, e, p}]
Model: REEL_WHISPER (vychozi large-v3-turbo). Na CPU bezi int8."""
import sys,os,json
os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS_WARNING','1')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from cesty import utf8; utf8()
from faster_whisper import WhisperModel
wav,out=sys.argv[1],sys.argv[2]; jaz=sys.argv[3] if len(sys.argv)>3 else 'cs'
try:
    import ctranslate2; gpu=ctranslate2.get_cuda_device_count()>0 and not os.environ.get('REEL_CPU')
except Exception: gpu=False
import soundfile as sf,numpy as np
A,sr=sf.read(wav,dtype='float32'); A=A.mean(1) if A.ndim>1 else A; assert sr==16000,sr  # wav z priprav.py je 16 kHz mono; PyAV se tak nepouziva
M=os.environ.get('REEL_WHISPER','large-v3-turbo'); seg=None
for dev,ct in([('cuda','float16'),('cuda','int8')] if gpu else [])+[('cpu','int8')]:  # stara karta (napr. Quadro K2200) float16 neumi -> dalsi moznost
    try:
        m=WhisperModel(M,device=dev,compute_type=ct); seg,_=m.transcribe(A,language=jaz,word_timestamps=True,vad_filter=False,beam_size=5,condition_on_previous_text=False); seg=list(seg); print('prepis na',dev,ct,file=sys.stderr); break
    except Exception as x: print('!!',dev,ct,'nejde:',str(x)[:120],file=sys.stderr)
if seg is None: raise SystemExit('prepis se nepovedl')
W=[dict(w=x.word.strip(),s=round(x.start,3),e=round(x.end,3),p=round(x.probability,3)) for s in seg for x in (s.words or []) if x.word.strip()]
json.dump(W,open(out,'w',encoding='utf-8'),ensure_ascii=False)
