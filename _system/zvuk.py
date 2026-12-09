"""Zvukovy design. Kazdy recept sklada vic vrstev (vzduch + telo + sub + detail), lehce obmenuje vysku, ma prostor a panoramu.
Cas udalosti = okamzik dopadu. Tonalni vrstvy ladi s hudbou (hudba.ton, vychozi G = 49 Hz)."""
import os,math
import numpy as np,soundfile as sf
from scipy.signal import butter,sosfilt,fftconvolve,resample
SR=48000; HERE=os.path.dirname(os.path.abspath(__file__)); rng=np.random.default_rng(7); G=49.
def flt(y,lo=None,hi=None,o=2):
    if lo: y=sosfilt(butter(o,lo,'high',fs=SR,output='sos'),y,0)
    if hi: y=sosfilt(butter(o,hi,'low',fs=SR,output='sos'),y,0)
    return y
def st(y): return np.repeat(y[:,None],2,1) if y.ndim==1 else y
def nrm(y): return y/(np.abs(y).max()+1e-9)
_c={}
def vz(name,pre=.35,post=1.2,pitch=1.,lo=None,hi=None):
    """vzorek z knihovny -> (zvuk, index vrcholu)"""
    if name not in _c:
        f=f'{HERE}/sfx/{name}.wav'
        if not os.path.exists(f): print('!! chybi zvuk sfx/'+name+'.wav, vrstva vynechana'); _c[name]=np.zeros((SR//10,2))
        else: _c[name]=sf.read(f,always_2d=True)[0]
    if not _c[name].any(): return np.zeros((480,2)),0
    y=_c[name]; y=y[:,[0,-1]]
    if pitch!=1: y=resample(y,int(len(y)/pitch))
    y=flt(y,lo,hi); pk=int(np.convolve(np.abs(y).max(1),np.ones(480)/480,'same').argmax()); a=max(0,pk-int(pre*SR)); y=y[a:pk+int(post*SR)].copy()
    n=min(len(y)//3,int(.35*SR)); y[-n:]*=np.linspace(1,0,n)[:,None]**2; n=min(max(1,pk-a),int(.12*SR)); y[:n]*=np.linspace(0,1,n)[:,None]; return nrm(y),pk-a
def sub(d=.9,f0=2.4,f1=1.,k=14):
    """hluboky dopad: klouzajici sinus s lehkou saturaci, aby byl slyset i z telefonu"""
    t=np.arange(int(d*SR))/SR; f=G*(f1+(f0-f1)*np.exp(-t*k)); p=2*np.pi*np.cumsum(f)/SR; y=np.sin(p)*np.exp(-t*6.5/d)*np.minimum(1,t/.004); y=np.tanh(2.2*y)/1.0+.18*np.sin(2*p)*np.exp(-t*9); y*=np.clip((d-t)/.08,0,1); return st(nrm(flt(y,28,900))),0
def svist(d=1.6,f0=350,f1=9500):
    """riser jako v referenci: uzky sum, ktery exponencialne stoupa a konci na dopadu"""
    n=int(d*SR); x=rng.standard_normal((n,2)); out=np.zeros((n,2)); t=np.linspace(0,1,n); c=f0*(f1/f0)**(t**2.4); L=2048; w=np.hanning(L)[:,None]; fr=np.fft.rfftfreq(L,1/SR)
    for i in range(0,n-L,L//4): out[i:i+L]+=np.fft.irfft(np.fft.rfft(x[i:i+L]*w,axis=0)*np.exp(-.5*(np.log2((fr+1)/c[i+L//2])/.33)**2)[:,None],axis=0)*w
    out=out/np.sqrt((out**2).mean()+1e-12)*(t**1.7)[:,None]; out*=np.clip((1-t)*n/SR/.03,0,1)[:,None]; return nrm(out),n
def zvon(ps=(16,24,36),d=2.2):
    """ticha tonalni zare nad slovem (kvinty nad zakladnim tonem)"""
    t=np.arange(int(d*SR))/SR; y=np.zeros((len(t),2))
    for i,p in enumerate(ps):
        for ch,de in((0,.9985),(1,1.0015)): y[:,ch]+=np.sin(2*np.pi*G*p*de*t+i)*np.exp(-t*(1.8+i*.7))/(1+i*.8)
    return nrm(y*np.minimum(1,t/.03)[:,None]*np.clip((d-t)/.3,0,1)[:,None]),0
def jiskra():
    """elektricke cvaknuti svetla, 1 snimek"""
    n=int(.034*SR); t=np.arange(n)/SR; y=np.sign(np.sin(2*np.pi*98*t+rng.random()*6))*.35+rng.standard_normal(n)*.5; y=flt(y,900,7500)*np.exp(-t*55); return st(nrm(y)),0
def R(*v): return float(rng.uniform(*v))
# (vrstva, posun s, dB, do dozvuku)
RECEPTY={
 'slovo':lambda:[(vz(str(rng.choice(['key-press','click-soft'])),.01,.12,R(.86,1.12),180,6000),0,0,.12)],
 'vzduch':lambda:[(vz(str(rng.choice(['whoosh_soft1','whoosh_soft2','whoosh_soft3'])),.3,.5,R(.92,1.15),260),0,0,.25)],
 'nastup':lambda:[(vz('whoosh_fast',.28,.4,R(.8,.95),140),-.02,-2,.2),(vz('whoosh_soft2',.3,.6,R(1.,1.2),1800),0,-7,.35),(vz('click',.01,.1,.8,200,7000),.0,-11,.1)],
 'duraz':lambda:[(vz('whoosh_fast',.3,.35,.82,120),-.05,-5,.2),(sub(.8),0,0,0),(vz('hit_low',.02,.5,.9,None,2600),0,-7,.3),(zvon(),.02,-19,.5)],
 'dopad':lambda:[(vz('impact-bass-1',.05,1.4,1.,30,5000),0,-3,.25),(sub(1.1,3.2),0,-2,0),(vz('whoosh_soft3',.05,1.,.8,900),.02,-11,.5),(zvon((8,12,24),2.6),.02,-18,.5)],
 'svih':lambda:[(vz('whoosh_pan',.4,.5,1.),0,-2,.2),(vz('whoosh-short',.25,.3,.8,200),-.04,-5,.2),(vz('whoosh_fast',.3,.4,.6,60,1200),0,-4,.1)],
 'riser':lambda:[(svist(),0,0,.15)],
 'zare':lambda:[(zvon((16,24,32),2.4),0,0,.6),(vz('sparkle',.1,1.,1.,2500),0,-8,.5)],
 'foto':lambda:[(vz('shutter',.02,.16,R(.95,1.2),700,9000),0,0,.15),(vz('whoosh_soft1',.15,.25,R(1.1,1.4),1200),0,-9,.2)],
 'blik':lambda:[(jiskra(),0,0,.15)]}
_n=int(.9*SR); _t=np.arange(_n)/SR; IR=flt(rng.standard_normal((_n,2))*np.exp(-_t*7.5)[:,None]*np.minimum(1,_t/.012)[:,None],350,6500); IR/=np.sqrt((IR**2).sum(0))
def mix(ev,L):
    """ev: [recept, cas, spicka dB, panorama -1..1]"""
    dry=np.zeros((L,2)); wet=np.zeros((L,2))
    for name,t,db,*p in ev:
        parts=[]
        for (y,pk),dt,d,rv in RECEPTY[name](): parts.append((y*10**(d/20),int((t+dt)*SR)-pk,rv))
        a=min(s for _,s,_ in parts); b=max(s+len(y) for y,s,_ in parts); buf=np.zeros((b-a,2)); w=np.zeros((b-a,2))
        for y,s,rv in parts: buf[s-a:s-a+len(y)]+=y; w[s-a:s-a+len(y)]+=y*rv
        if not np.abs(buf).max(): continue  # vsechny vrstvy chybi
        k=10**(db/20)/np.abs(buf).max(); pan=p[0] if p else 0; g=np.array([math.cos((pan+1)*math.pi/4),math.sin((pan+1)*math.pi/4)])*math.sqrt(2)*k
        o=max(0,-a); s=max(0,a); m=min(len(buf)-o,L-s)
        if m>0: dry[s:s+m]+=buf[o:o+m]*g; wet[s:s+m]+=w[o:o+m]*g
    return dry+np.stack([fftconvolve(wet[:,i],IR[:,i])[:L] for i in(0,1)],1)*.8
def hudba(y,L,h):
    """h.prubeh: [cas, dB, otevreni 0..1]; 0 = tlumene pod dolni propusti, 1 = plny zvuk. Skok = dva body tesne za sebou."""
    y=y[:L]; y=np.pad(y,((0,L-len(y)),(0,0))); y=y/np.sqrt((y**2).mean()); k=np.array(h.get('prubeh',[[0,0,1]]),float); t=np.arange(L)/SR; g=10**(np.interp(t,k[:,0],k[:,1])/20); o=np.interp(t,k[:,0],k[:,2])
    y=(flt(y,None,420)*np.sqrt(1-o)[:,None]+y*np.sqrt(o)[:,None])*(g*10**(h.get('db',-30)/20))[:,None]; n=int(.5*SR); y[-n:]*=np.linspace(1,0,n)[:,None]; return y
