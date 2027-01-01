// The titles of the long trailer, as see-through pictures in out/cap. W=1920 node trailer_titles.cjs
const fs=require('fs');const W=+(process.env.W??1920),OUT=(process.env.OUT??__dirname+'/out')+'/cap';fs.mkdirSync(OUT,{recursive:true});
const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:720},deviceScaleFactor:W/1280});
const css=`*{margin:0}body{background:transparent;font-family:Inter;color:#fff6df}.c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.h{font:italic 900 104px/1 Inter;letter-spacing:-.025em;color:#f6c628;text-shadow:0 3px 0 #a81a15,0 5px 0 #7d1512,0 10px 34px rgba(0,0,0,.65),0 0 3px #000}.h.w{color:#fff6df;text-shadow:0 8px 30px rgba(0,0,0,.7),0 0 4px rgba(0,0,0,.6)}
.b{display:inline-block;font:italic 900 46px/1 Inter;letter-spacing:-.01em;color:#c3201a;background:#f6c628;padding:.26em .5em;border:4px solid #1f5f9e;border-radius:7px;box-shadow:0 6px 22px rgba(0,0,0,.45)}.l{position:absolute;left:64px;bottom:64px}.s{font:italic 800 30px/1.2 Inter;text-shadow:0 2px 8px #000,0 0 3px #000}`;
const shot=async(n,h)=>{await p.setContent(`<style>${css}</style>${h}`);await p.evaluate(()=>document.fonts.ready);await p.screenshot({path:`${OUT}/${n}.png`,omitBackground:true})};
const big={fly:'FLY THE CITY',guns:'PICK YOUR GUN',time:'STOP TIME',smash:'BREAK IT ALL',sharks:'FREE THE SHARKS',lands:'FIGHT ACROSS<br>THE PHILIPPINES',storm:'SURVIVE THE STORM',out:'THEN THE LIGHTS GO OUT',last:'ONE KILL LEFT'};
for(const [k,a] of Object.entries(big))await shot(k,`<div class=c><div class="h${k==='out'?' w':''}" ${k==='out'?'style="font-size:64px"':''}>${a}</div></div>`);
const low={g_ar:'AR-15',g_volk:'VOLK',g_summit:'SUMMIT',g_kestrel:'KESTREL 9',g_rpg:'RPG',palawan:'PALAWAN',mall_of_asia:'MALL OF ASIA',terraces:'RICE TERRACES',manila_zoo:'MANILA ZOO',megamall:'MEGAMALL',treetops:'THE TREETOPS',abo:'ASHFALL TOWN',intramuros:'INTRAMUROS',laot:'OPEN SEA',binondo:'BINONDO',vigan:'VIGAN',divisoria:'DIVISORIA',bgc:'BGC',glorietta:'GLORIETTA',ali_mall:'ALI MALL',ocean_park:'OCEAN PARK'};
for(const [k,a] of Object.entries(low))await shot(k,`<div class=l><div class=b>${a}</div></div>`);
await shot('engine',`<div class=l><div class=s style="font-size:20px;font-style:normal;font-weight:600;opacity:.85">Captured in-engine</div></div>`);
const logo=`<div class=b style="font-size:160px;border-width:9px;border-radius:16px">SABIT</div>`;
await shot('logo',`<div class=c>${logo}</div>`);
await shot('end',`<div class=c>${logo}<div class=s style="font-size:38px;font-weight:900;margin-top:24px">HANG ON, PHILIPPINES</div></div>`);
await b.close()})()
