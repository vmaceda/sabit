"""The sound of the five-minute trailer, with a few announcer lines at set times (voice in trailer_5min.json). Run voice_off.py first.
OUT=<folder with the clips> python trailer_sound.py   writes OUT/mix.wav, to be put on the cut picture"""
import numpy as np,subprocess,soundfile as sf,pyloudnorm as pyln,json,os,sys
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import maximum_filter1d,uniform_filter1d,minimum_filter1d
from scipy.signal import resample_poly,butter,sosfilt
HERE=os.path.dirname(os.path.abspath(__file__));os.chdir(os.environ.get('OUT',HERE+'/out'));DRAFT='draft' in sys.argv
FPS=int(os.environ.get('FPS',30));SR=48000;W,H=(640,360) if DRAFT else (int(os.environ.get('W',1920)),int(os.environ.get('H',1080)));MUS=HERE+'/../../public/audio/'
P=json.load(open(os.environ.get('CUT',HERE+'/trailer_5min.json')))
# sections: start second, seconds in a bar, then [clip, second in the clip, bars, title, title from, title for]
plan=[]
for s in P['sections']:
    t=s['at'];bar=s['bar']
    for c,a,b,*cap in s['cut']:
        i=round(t*FPS);t+=b*bar;plan.append([c,a,i,round(t*FPS)-i,cap])
plan[0][2]=0
for a,b in zip(plan,plan[1:]):a[3]=b[2]-a[2]
total=plan[-1][2]+plan[-1][3];print('seconds',total/FPS,'shots',len(plan))
# ------------------------------------------------------------------ sound
N=int(total/FPS*SR);game=np.zeros((N,2))
def clip(c,s,n):
    """The sound of a clip, slowed down where the picture is."""
    x,_=sf.read('clean/'+c+'.wav',always_2d=True);clock=np.array([0]+json.load(open(c+'.json')))
    f=(np.arange(int(n/FPS*SR))/SR+s)*FPS;at=np.interp(f,np.arange(len(clock)),clock)*SR;i=np.clip(at,0,len(x)-2);j=i.astype(int);w=(i-j)[:,None];y=x[j]*(1-w)+x[j+1]*w;y[at>=len(x)-2]=0;return y
for i,(c,s,a,n,cap) in enumerate(plan):
    if c=='BLACK':continue
    m=min(n+10,len(json.load(open(c+'.json')))-round(s*FPS));x=clip(c,s,max(1,m));L=int(n/FPS*SR);k=int(.012*SR);x[:k]*=np.linspace(0,1,k)[:,None]
    if len(x)>L:x[L:]*=(np.linspace(1,0,len(x)-L)**2)[:,None]
    x*=P.get('gain',{}).get(c,1);o=round(a/FPS*SR);x=x[:N-o];game[o:o+len(x)]+=x
M=pyln.Meter(SR);game*=10**((-17-M.integrated_loudness(game))/20)
music=np.zeros((N,2))
for m in P['music']:
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',MUS+m['file'],'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,np.float32).reshape(-1,2).astype(float)
    x=x*10**((-19-M.integrated_loudness(x))/20);a,z=m['from'],m['to'];o=int(a*SR);y=x[int((a+m['shift'])*SR):int((z+m['shift'])*SR)].copy();u=int(m.get('in',.02)*SR);v=int(m.get('out',.6)*SR);y[:u]*=np.linspace(0,1,u)[:,None];y[-v:]*=(np.linspace(1,0,v)**1.5)[:,None];y=y[:N-o];music[o:o+len(y)]+=y
T=np.arange(N)/SR;vol=np.interp(T,*zip(*P['volume']));music*=vol[:,None]
rng=np.random.default_rng(4);extra=np.zeros((N,2))
def put(at,y,g):
    o=int(at*SR);y=y if y.ndim==2 else np.stack([y,y],1)
    if o<0:y=y[-o:];o=0
    y=y[:N-o];extra[o:o+len(y)]+=y*g
def boom(d=2.6):
    t=np.arange(int(d*SR))/SR;f=34+70*np.exp(-t*9);y=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*1.7);n=sosfilt(butter(2,420,'low',fs=SR,output='sos'),rng.standard_normal(len(t)))*np.exp(-t*5);return np.tanh(1.8*(y+n*.9))*.8
def riser(d=3):
    t=np.arange(int(d*SR))/SR;k=t/d;n=rng.standard_normal((len(t),2));lo=sosfilt(butter(2,[300,1200],'band',fs=SR,output='sos'),n,0);hi=sosfilt(butter(2,[1800,7000],'band',fs=SR,output='sos'),n,0);f=90*2**(k*2.5);s=np.sin(2*np.pi*np.cumsum(f)/SR)[:,None]*.25;return (lo*(1-k)[:,None]+hi*k[:,None]*.8+s)*(k**2.2)[:,None]*.5
def beat():
    t=np.arange(int(.5*SR))/SR;th=lambda t0,g:np.where(t>t0,np.sin(2*np.pi*(52*(t-t0)+6*(1-np.exp(-(t-t0)*30))))*np.exp(-np.maximum(0,t-t0)*16),0)*g;return th(0,1)+th(.2,.7)
for a in P['boom']:put(a,boom(),.55)
for a,d in P['riser']:put(a-d,riser(d),.34)
for a,z,e in P['heart']:
    for h in np.arange(a,z,e):put(h,beat(),.6)
h=480;e=np.sqrt((game[:N//h*h].reshape(-1,h,2)**2).mean((1,2)));e=uniform_filter1d(maximum_filter1d(e,25),25);g=1/(1+np.clip(e/.12,0,3)*.35);music*=np.interp(np.arange(N),np.arange(len(g))*h,g)[:,None]
voice=np.zeros((N,2));talk=np.zeros(N)
for at,k in P.get('voice',[]):
    x,r=sf.read(MUS+f'announcer/announcer_{k}.ogg');x=x if x.ndim==1 else x.mean(1);x=x if r==SR else resample_poly(x,SR//r,1);e=np.where(np.abs(x)>.01)[0];x=x[:e[-1]+2400]
    x=x*10**((-15-M.integrated_loudness(x))/20);o=int(at*SR);voice[o:o+len(x)]+=x[:,None];talk[o-4800:o+len(x)+7200]=1
talk=uniform_filter1d(talk,9600);game*=(10**(-5*talk/20))[:,None];music*=(10**(-7*talk/20))[:,None];extra*=(10**(-4*talk/20))[:,None]
mix=game+music+extra+voice;f=int(.5*SR);mix[-f:]*=np.linspace(1,0,f)[:,None]
for _ in range(3):
    mix*=10**((-14-M.integrated_loudness(mix))/20);pk=np.abs(mix).max(1);gr=np.minimum(1,.84/np.maximum(pk,1e-9));mix*=uniform_filter1d(minimum_filter1d(gr,481),241)[:,None]
mix=np.clip(mix,-.845,.845);print('LUFS %.1f peak %.2f'%(M.integrated_loudness(mix),np.abs(mix).max()));sf.write('mix.wav',mix,SR,subtype='PCM_24')
for k,x in dict(game=game,music=music,effects=extra,voice=voice).items():sf.write(f'stem_{k}.flac',np.clip(x,-1,1),SR)
