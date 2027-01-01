// Films a scene of scenes.cjs in the running game. See README.md.
// node film.cjs <scene> <dry|prev|rec> [from] [to] [tag]   Env: W, H, FPS, QUALITY, EVERY, SEED, URL, OUT, SCENES
const {chromium}=require('playwright');const fs=require('fs');const {spawn}=require('child_process');
(async()=>{const [name,mode,from=0,to=20,tag='']=process.argv.slice(2);const W=+(process.env.W??1280),HH=+(process.env.H??720);const OUT=process.env.OUT??`${__dirname}/out`;fs.mkdirSync(OUT,{recursive:true});const SC=require(require('path').resolve(process.env.SCENES??`${__dirname}/scenes.cjs`))[name];const LEAD=SC.lead??0;const F=+from+LEAD,T=+to+LEAD,FPS=+(process.env.FPS??30);
const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});const ctx=await b.newContext({viewport:{width:W,height:HH}});const p=await ctx.newPage();
p.on('pageerror',e=>console.log('PAGEERR',String(e.stack).slice(0,500)));
await p.addInitScript(({s,m,h,dt})=>{window.SEED=s;window.MAXSEC=m;window.HOOK=h;window.DT=window.VDT=dt},{dt:1/FPS,h:process.env.HOOK??1,s:+(process.env.SEED??SC.seed??7),m:T+3});
await p.addInitScript(fs.readFileSync(__dirname+'/core.js','utf8'));await p.addInitScript(fs.readFileSync(__dirname+'/pilot.js','utf8'));
await p.addInitScript(fs.readFileSync(__dirname+'/hero.js','utf8'));await p.addInitScript(q=>localStorage.setItem('sabit.settings.v1',JSON.stringify({quality:q,...{}})),process.env.QUALITY??'high');
await p.goto(process.env.URL??'http://localhost:5173/');await p.waitForFunction(()=>window.sabit,null,{timeout:120000});
await p.addStyleTag({content:'.pausebtn,.lockhint,.fps{display:none!important}'+(SC.css??'')});
await p.evaluate(async([st,sd])=>{const g=sabit;g.engine.renderer.setAnimationLoop(null);g.settings.stepDown=()=>false;g.settings.ceiling=null;g.engine.applyQuality();g.engine.adaptResolution=()=>{};g.engine.dynScale=1;g.engine.resize();g.input.requestLock=()=>{};g.settings.values.weather=false;g.settings.values.musicVolume=0;g.settings.values.motionBlur=false;
 if(st!=='manila'){const I=await import('/src/world/stages/index.ts'),B=await import('/src/world/stages/StageBuilder.ts'),PA=await import('/src/fx/PlaceAssets.ts');g.settle({id:st,seed:sd},st,[I,B],await B.loadStageModels(st),await PA.loadPlace(st))}
 g.audio.resume();g.music.unlock?.();window.render0=g.engine.render.bind(g.engine);window.V=g.player.position.constructor;await REC.sleep(2500);REC.seed(window.SEED)},[SC.stage??'manila',SC.stageSeed??3]);
await p.evaluate(()=>makeHero().then(()=>1));await p.evaluate(SC.setup);await p.evaluate(`window.LEAD=${SC.lead??0};window.stageNow=${SC.stageNow?`()=>{const g=sabit;${SC.stageNow}}`:'null'}`);await p.evaluate(SC.step?`window.sceneStep=${SC.step}`:'window.sceneStep=null');
if(mode==='prev')await p.evaluate(()=>{sabit.engine.dynScale=.5;sabit.engine.resize()});
await p.evaluate(()=>{window.P=window.P??makePilot();P.log=[];const g=sabit;const hurt=g.player.hurt.bind(g.player);g.player.hurt=(a,...r)=>hurt(a*(window.SOFT??.3),...r);
 for(const k of ['botKilled','playerDied'])g.events.on(k,e=>P.log.push([+(REC.t-LEAD).toFixed(2),k,e.weapon??'',e.headshot?'HS':'',e.throughCover?'COVER':'']));
 window.one=async(draw)=>{const t=REC.t-LEAD;DT=VDT*Math.max(.09,t<0?1:window.RATE?.(t)??1);if(t<-.02){P.mode='none';sabit.input.mouse.clear();sabit.player.protect=9;if(sabit.match)sabit.commentator.cue=()=>{}}else{if(stageNow){delete sabit.commentator.cue;const f=stageNow;stageNow=null;f()}window.sceneStep?.(t,DT)}P.tick(DT);g.engine.render=draw?render0:()=>{};await REC.step(DT);return sabit.state}});
await p.evaluate(()=>{const g=sabit,e=g.engine,first=g.player.applyCamera.bind(g.player);g.player.applyCamera=(c,...r)=>{const fov=first(c,...r);if(window.CAM)for(const b of g.bots.bots)b.badge?.layers.set(5);return window.CAM?(window.FOV=window.CAM(REC.t-LEAD,VDT,c)??40):fov};
 const set=e.setFov.bind(e);e.setFov=f=>set(window.CAM?FOV:f);let v=false;Object.defineProperty(e,'viewVisible',{get:()=>v&&!window.CAM,set:x=>{v=x}})});
await p.evaluate(()=>REC.begin());
const out=`${OUT}/${name}${tag}`;let ff=null;if(mode==='rec'){ff=spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-c:v','mjpeg','-r',String(FPS),'-i','-','-c:v','libx264','-crf','14','-preset','fast','-pix_fmt','yuv420p',out+'.mp4'],{stdio:['pipe','inherit','inherit']})}
if(mode==='prev')for(const f of fs.readdirSync(OUT))if(f.replace(/_\d+\.jpg$/,'')===`pv_${name}${tag}`)fs.unlinkSync(`${OUT}/${f}`);
let N=Math.round(T*FPS);const A=Math.round(F*FPS);const t0=Date.now();const every=+(process.env.EVERY??15);
const clock=[];let now=0;
for(let i=0;i<N;){const inside=i>=A;
 if(mode==='dry'||!inside){const n=Math.min(30,(mode==='dry'?N:A)-i);const L=await p.evaluate(async n=>{for(let k=0;k<n;k++)await one(false);const q=sabit.player;return [REC.t.toFixed(1),sabit.state,'sp',q.speed.toFixed(0),'at',q.position.toArray().map(v=>v.toFixed(0)).join(','),'hp',q.health.toFixed(0),'en',P.enemies().length,P.target?'T':'',sabit.zip.attached,sabit.weapons.current].join(' ')},n);i+=n;if(mode==='dry'&&!process.env.QUIET)console.log(L);continue}
 const draw=mode==='rec'||(i-A)%every===0;now=await p.evaluate(async d=>{await one(d);return REC.t},draw);clock.push(+(now-F).toFixed(4));if(draw){const buf=await p.screenshot({type:'jpeg',quality:mode==='rec'?95:80});if(mode==='rec'){if(!ff.stdin.write(buf))await new Promise(r=>ff.stdin.once('drain',r));if((i-A)%60===0)console.log('frame',i-A,'of',N-A,((Date.now()-t0)/1000|0)+'s')}else fs.writeFileSync(`${OUT}/pv_${name}${tag}_${String(i).padStart(5,'0')}.jpg`,buf)}i++;if(now>=T-1e-6)break;if(i>=N&&now<T)N++}
console.log('LOG',JSON.stringify(await p.evaluate(()=>P.log)));
if(mode!=='dry'||process.env.WAV){const a=Buffer.from(await p.evaluate(()=>REC.wav()),'base64');const hd=Buffer.alloc(44);hd.write('RIFF',0);hd.writeUInt32LE(36+a.length,4);hd.write('WAVEfmt ',8);hd.writeUInt32LE(16,16);hd.writeUInt16LE(1,20);hd.writeUInt16LE(2,22);hd.writeUInt32LE(48000,24);hd.writeUInt32LE(192000,28);hd.writeUInt16LE(4,32);hd.writeUInt16LE(16,34);hd.write('data',36);hd.writeUInt32LE(a.length,40);const cut=Math.round(F*48000)*4;const body=a.subarray(cut);hd.writeUInt32LE(36+body.length,4);hd.writeUInt32LE(body.length,40);fs.writeFileSync(out+'.wav',Buffer.concat([hd,body]))}
if(ff)fs.writeFileSync(out+'.json',JSON.stringify(clock));
if(ff){ff.stdin.end();await new Promise(r=>ff.on('close',r))}
console.log('DONE',name,mode,((Date.now()-t0)/1000|0)+'s');await b.close()})().catch(e=>{console.log('FAIL',e.stack.slice(0,900));process.exit(1)})
