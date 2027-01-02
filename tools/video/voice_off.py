"""Takes the announcer out of filmed clips: finds his recordings in each .wav and subtracts them.
OUT=<folder with the clips> python voice_off.py <scene>...   writes OUT/clean/<scene>.wav"""
import sys,glob,os,json,numpy as np,soundfile as sf
from scipy.signal import fftconvolve,lfilter
from multiprocessing import Pool
HERE=os.path.dirname(os.path.abspath(__file__));H=os.environ.get('OUT',HERE+'/out')+'/';O=H+'clean/';A=HERE+'/../../public/audio/announcer/';SR=48000;os.makedirs(O,exist_ok=True)
pre=lambda x:lfilter([1,-.95],[1],x)
from scipy.signal import resample_poly
def load(f):
    v,r=sf.read(f);return v if r==SR else resample_poly(v,SR//(g:=__import__('math').gcd(SR,r)),r//g)
V={os.path.basename(f)[10:-4]:load(f) for f in glob.glob(A+'*.ogg')}
RADIO={os.path.basename(f)[:-4]:load(f) for f in glob.glob(A+'../taunts/*.ogg')}   # the flyovers have no player, so no radio either
V={k:(v if v.ndim==1 else v.mean(1)) for k,v in V.items()};RADIO={k:(v if v.ndim==1 else v.mean(1)) for k,v in RADIO.items()}
def find(m,M,v):
    """Best place of v in m: normalised correlation where at least .25 s overlaps."""
    w=pre(v);n=len(m);c=fftconvolve(M,w[::-1]);E=np.concatenate([[0],np.cumsum(w**2)]);G=np.concatenate([[0],np.cumsum(M**2)])
    lag=np.arange(len(c))-(len(w)-1);a=np.clip(lag,0,n);b=np.clip(lag+len(w),0,n);ew=E[b-lag]-E[a-lag];em=G[b]-G[a]
    q=c/np.sqrt(ew*em+1e-9);q[(b-a)<SR*.25]=0;q[ew<1e-3]=0;i=int(np.argmax(q));return q[i],int(lag[i])
def sub(x,v,lag):
    a=max(0,lag);b=min(len(x),lag+len(v));r=v[a-lag:b-lag];L=b-a
    # short filter for the whole line, then a slowly moving level (the game has a limiter on the voice)
    K=8;R=np.stack([np.roll(np.pad(r,(K,K)),k-K)[K:K+L] for k in range(2*K+1)],1);T=x[a:b].mean(1)
    P=np.stack([pre(R[:,k]) for k in range(R.shape[1])],1);W=1/(np.sqrt(np.convolve(pre(T)**2,np.ones(2400)/2400,'same'))+1e-4)
    h=np.linalg.solve((P*W[:,None]**2).T@P+1e-6*np.eye(P.shape[1])*((P*W[:,None])**2).sum()/P.shape[1],(P*W[:,None]**2).T@pre(T));y=R@h
    p=pre(y);t=pre(T);B=1440;g=[];s=[]
    for i in range(0,L,B//2):
        q=slice(i,i+B);e=(p[q]**2).sum();g.append((p[q]*t[q]).sum()+e0*1.0 if (e0:=e*.5+1e-6) else 0);s.append(e+e0)
    k=np.clip(np.array(g)/np.array(s),.5,1.3);y=y*np.interp(np.arange(L),np.arange(len(k))*B//2+B//2,k);o=x.copy();o[a:b]-=y[:,None];return o,y
def one(n):
    x,_=sf.read(H+n+'.wav');hits=[];V=dict(globals()['V'],**(RADIO if n.startswith('drone') else {}));y=x.copy()
    for turn in range(5):
        m=y.mean(1);M=pre(m);W=1/(np.sqrt(np.convolve(M**2,np.ones(2400)/2400,'same'))+1e-4);M=M*W
        b=max((*find(m,M,v),k) for k,v in V.items())
        if b[0]<.235:hits.append(('stop',round(b[0],3),b[2]));break
        z,voice=sub(y,V[b[2]],b[1]);a=max(0,b[1]);e=min(len(x),b[1]+len(V[b[2]]))
        M2=pre(z.mean(1))*W;w=pre(V[b[2]])[a-b[1]:e-b[1]];left=(M2[a:e]*w).sum()/np.sqrt((w**2).sum()*(M2[a:e]**2).sum())
        hits.append((b[2],round(b[1]/SR,3),round(b[0],3),round(left,3),round(20*np.log10(voice.std()/x[a:e].std()),1)));y=z
    sf.write(O+n+'.wav',y,SR,subtype='PCM_24');return n,hits
if __name__=='__main__':
    L=sys.argv[1:]
    with Pool(4) as p:
        for n,h in p.imap(one,L):print(n,*h,flush=True)
