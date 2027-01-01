"""Cuts filmed scenes to the beat, with captions, the game's sound and its music: python edit.py (needs numpy, scipy, soundfile, pyloudnorm, ffmpeg)."""
import numpy as np,subprocess,soundfile as sf,pyloudnorm as pyln,json,os
HERE=os.path.dirname(os.path.abspath(__file__));os.chdir(os.environ.get('OUT',HERE+'/out'))
MUSIC=os.path.join(HERE,'../../public/audio/game-1.mp3')
BAR=240/140;FPS=30;SR=48000;OFF=.1  # the music is 140 to the minute, and its first beat falls at 0.1 s
# clip file, start in it, bars, caption, caption start
SEG=json.load(open(HERE+'/cut.json'))
t=0;plan=[]
for c,s,b,cap,cs in SEG:
    a=round(t*BAR*FPS);t+=b;z=round(t*BAR*FPS);plan.append((c,s,a,z-a,cap,cs))
total=round(t*BAR*FPS);print('seconds',total/FPS)
os.makedirs('cut',exist_ok=True);jobs=[]
for i,(c,s,a,n,cap,cs) in enumerate(plan):
    d=n/FPS;f=f'[0:v]trim=start_frame={round(s*FPS)},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=6'
    inp=['-i',c+'.mp4'];
    if c=='END':
        inp=['-i','final.mp4'];f='[0:v]trim=start_frame=330,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=9,gblur=8'
    if i==0:f+=",fade=t=in:d=0.25"
    f+='[b]';last='b'
    for k,(name,st,en) in enumerate([x for x in ([('title',.15,1.75)] if i==0 else [])]+([(cap,cs,min(d-.12,cs+3.2))] if cap else [])):
        inp+=['-loop','1','-framerate','30','-t',str(d+1),'-i',f'cap/{name}.png']
        big=name in('title','end')
        en2=d+9 if name=='end' else en
        f+=f";[{k+1}:v]format=rgba,fade=t=in:st={st}:d=0.12:alpha=1,fade=t=out:st={en2-.15}:d=0.15:alpha=1[c{k}];[{last}][c{k}]overlay=x='{0 if big else f'-60*pow(max(0,1-(t-{st})/0.22),3)'}':y=0:enable='between(t,{st},{en2})'[o{k}]";last=f'o{k}'
    if c=='END':f+=f";[{last}]fade=t=out:st={d-.6}:d=0.6[z]";last='z'
    jobs.append(['ffmpeg','-y','-v','error',*inp,'-filter_complex',f,'-map',f'[{last}]','-frames:v',str(n),'-r','30','-c:v','libx264','-crf','16','-preset','medium','-pix_fmt','yuv420p',f'cut/{i:02d}.mp4'])
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(3) as ex:
    for r in ex.map(lambda j:subprocess.run(j,capture_output=True,text=True),jobs):
        if r.returncode:print(r.stderr[-600:]);raise SystemExit
# sound
N=int((total/FPS)*SR);fx=np.zeros((N,2))
for i,(c,s,a,n,cap,cs) in enumerate(plan):
    if c=='END':continue
    x,_=sf.read(c+'.wav',always_2d=True);p=round(s*SR);L=round(n/FPS*SR);tail=int(.35*SR);x=x[p:p+L+tail].copy()
    k=int(.012*SR);x[:k]*=np.linspace(0,1,k)[:,None]
    if len(x)>L:x[L:]*=(np.linspace(1,0,len(x)-L)**2)[:,None]
    o=round(a/FPS*SR);x=x[:N-o];fx[o:o+len(x)]+=x
raw=subprocess.run(['ffmpeg','-v','error','-ss',str(OFF),'-i',MUSIC,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
mu=np.frombuffer(raw,np.float32).reshape(-1,2)[:N].astype(float).copy()
m=pyln.Meter(SR);fx*=10**((-16-m.integrated_loudness(fx))/20);mu*=10**((-20.5-m.integrated_loudness(mu))/20)
from scipy.ndimage import maximum_filter1d,uniform_filter1d
h=480;e=np.sqrt((fx[:N//h*h].reshape(-1,h,2)**2).mean((1,2)));e=uniform_filter1d(maximum_filter1d(e,25),25);g=1/(1+np.clip(e/.12,0,3)*.35);g=np.interp(np.arange(N),np.arange(len(g))*h,g)
# the music comes up for the end card
endn=plan[-1];eo=round(endn[2]/FPS*SR);g[eo:]*=np.linspace(1,1.7,N-eo)
mix=fx+mu*g[:,None];f=int(1.2*SR);mix[-f:]*=np.linspace(1,0,f)[:,None]
mix*=10**((-14-m.integrated_loudness(mix))/20)
# soft limit
from scipy.ndimage import minimum_filter1d
pk=np.abs(mix).max(1);lim=.89;gr=np.minimum(1,lim/np.maximum(pk,1e-9));gr=uniform_filter1d(minimum_filter1d(gr,481),241);mix=np.clip(mix*gr[:,None],-.891,.891)
print('LUFS',m.integrated_loudness(mix),'peak',np.abs(mix).max());sf.write('mix.wav',mix,SR,subtype='PCM_16')
open('list.txt','w').write(''.join(f"file 'cut/{i:02d}.mp4'\n" for i in range(len(plan))))
subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-i','list.txt','-i','mix.wav','-c:v','libx264','-crf','23','-preset','slow','-pix_fmt','yuv420p','-c:a','aac','-b:a','224k','-movflags','+faststart','-shortest','sabit_gameplay.mp4'],check=True)
