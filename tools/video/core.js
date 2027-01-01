// Runs in the page before the game: a clock that only moves when told to, and sound rendered offline in step with it.
(()=>{
 const real=performance.now.bind(performance),rst=window.setTimeout.bind(window),rct=window.clearTimeout.bind(window);
 const R=window.REC={on:false,t:0,base:0,timers:new Map(),n:1e6,real,sleep:ms=>new Promise(r=>rst(r,ms))};
 performance.now=()=>R.on?R.base+R.t*1000:real();
 window.setTimeout=(f,ms=0,...a)=>{if(!R.on)return rst(f,ms,...a);const id=R.n++;R.timers.set(id,{at:R.t*1000+ms,f:()=>f(...a)});return id};
 window.clearTimeout=id=>{if(R.timers.delete(id))return;rct(id)};
 let seed=window.SEED??7;Math.random=()=>{seed=(seed+0x6D2B79F5)|0;let t=Math.imul(seed^(seed>>>15),1|seed);t=(t+Math.imul(t^(t>>>7),61|t))^t;return((t^(t>>>14))>>>0)/4294967296};
 R.seed=s=>{seed=s};
 const Off=window.OfflineAudioContext;
 class Ctx extends Off{constructor(){super(2,48000*(window.MAXSEC??40),48000);R.ctx=this;this.live=false}
  get state(){return 'running'} resume(){return Promise.resolve()} close(){return Promise.resolve()} go(){return super.resume()}
  createMediaElementSource(el){const g=this.createGain();el.out=g;return g}}
 window.AudioContext=Ctx;
 const cache=new Map();
 // A media element whose sound goes through the offline context.
 window.Audio=class extends EventTarget{constructor(){super();this.src='';this.paused=true;this.currentTime=0;this.volume=1;this.loop=false;this.duration=NaN}
  play(){this.paused=false;if(!R.on||/game-|MainMenu/.test(this.src))return Promise.resolve();const my=this.id=(this.id??0)+1,src=this.src;
   const run=b=>{if(this.id!==my||this.paused)return;this.duration=b.duration;this.onloadedmetadata?.();const s=R.ctx.createBufferSource();s.buffer=b;s.connect(this.out);s.start();this.node=s;window.setTimeout(()=>{if(this.id===my&&!this.paused){this.paused=true;this.onended?.()}},b.duration*1000)};
   if(cache.has(src))run(cache.get(src));else{const p=fetch(src).then(r=>r.arrayBuffer()).then(a=>R.ctx.decodeAudioData(a)).then(b=>{cache.set(src,b);run(b)});R.wait=(R.wait??[]);R.wait.push(p)}
   return Promise.resolve()}
  pause(){this.paused=true;this.id=(this.id??0)+1;try{this.node?.stop()}catch{}this.node=null}};
 R.begin=async()=>{R.t=0;R.base=real();R.on=true;const c=R.ctx;const p=c.suspend(0);R.done=c.startRendering();await p;sabit.engine.last=performance.now()};
 R.step=async(dt)=>{for(const [id,x] of [...R.timers])if(x.at<=(R.t+dt)*1000){R.timers.delete(id)
   ;x.f()}
  // Sound moves in blocks of 128 samples; a step shorter than that waits for the next.
  const c=R.ctx,block=x=>Math.ceil(x*375-1e-6);if(block(R.t+dt)>block(R.t)){const p=c.suspend(R.t+dt);c.go();await p}R.t+=dt;
  sabit.engine.tick(performance.now());if(R.wait?.length){await Promise.all(R.wait);R.wait=[]}
  for(const a of document.getAnimations()){const k=a.currentTime??0;if(a.playState==='running')a.pause();a.k??=0;a.k+=dt*1000;const e=a.effect?.getComputedTiming().endTime??0;if(a.k>=e&&Number.isFinite(e))a.finish();else a.currentTime=a.k}};
 R.wav=async()=>{const c=R.ctx;const end=Math.ceil(R.t*48000);c.go();const b=await R.done;const L=b.getChannelData(0),Q=b.getChannelData(1);const o=new Int16Array(end*2);for(let i=0;i<end;i++){o[i*2]=Math.max(-1,Math.min(1,L[i]))*32767;o[i*2+1]=Math.max(-1,Math.min(1,Q[i]))*32767}let s='';const u=new Uint8Array(o.buffer);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode(...u.subarray(i,i+32768));return btoa(s)};
})();
