// Plays through the game's own keys and mouse.
window.makePilot=()=>{const g=sabit,pl=g.player,inp=g.input,V=pl.position.constructor;
const P={g,V,mode:'hunt',log:[],target:null,goal:null,turn:11,ring:60,fovLimit:1.25,hookOn:0,hookOff:0,heading:pl.yaw,next:0,errY:0,errP:0,ads:true,range:60,
 key(c,on){on?inp.keys.add(c):inp.keys.delete(c)},tapAt:new Map(),tap(c){P.key(c,true);P.tapAt.set(c,3)},
 look(yaw,pitch,dt,k=P.turn){let dy=Math.atan2(Math.sin(yaw-pl.yaw),Math.cos(yaw-pl.yaw)),dp=pitch-pl.pitch;P.errY=dy;P.errP=dp;const m=12*dt,f=1-Math.exp(-k*dt),c=v=>Math.max(-m,Math.min(m,v*f));const gain=.0021*g.settings.values.mouseSensitivity*(g.weapons.aimScale||1);inp.mouseX=-c(dy)/gain;inp.mouseY=-c(dp)/gain;return Math.hypot(dy,dp)},
 angles(p){const e=pl.eyePosition,d=p.clone().sub(e);return [Math.atan2(-d.x,-d.z),Math.atan2(d.y,Math.hypot(d.x,d.z)),d.length()]},
 clear(p){const e=pl.eyePosition,d=p.clone().sub(e),l=d.length();const h=g.physics.raycast(e,d.divideScalar(l),l-.5,3);return !h},
 enemies(){return g.bots.bots.filter(b=>b.side===1&&b.hp>0&&b.protect<=0)},
 chest:b=>b.pos.clone().setY(b.pos.y+1.22),
 choose(){let best=null,bs=1e9;for(const b of P.enemies()){const c=P.chest(b),[y,p,l]=P.angles(c);if(l>P.range||!P.clear(c))continue;const a=Math.hypot(Math.atan2(Math.sin(y-pl.yaw),Math.cos(y-pl.yaw)),p-pl.pitch);if(a>P.fovLimit)continue;const s=a*22+l*.35-(b===P.target?9:0);if(s<bs){bs=s;best=b}}return best},
 shoot(b,dt){const ts=g.focus.scale||1,ps=g.focus.playerScale||1;const d=P.chest(b);if(P.head)d.y+=.4;const l=d.distanceTo(pl.eyePosition);
   d.addScaledVector(b.vel,(l/520+dt)*ts).addScaledVector(pl.velocity,-dt*ps);const [y,p]=P.angles(d);const r=pl.recoil;const wy=y-r.yaw*.9,wp=p-r.pitch*.9;
   // Lead the turn itself, as a practised hand does.
   let fy=0,fp=0;if(P.was&&P.was.b===b){fy=Math.atan2(Math.sin(wy-P.was.y),Math.cos(wy-P.was.y));fp=wp-P.was.p;if(Math.abs(fy)>.4)fy=fp=0}P.was={b,y:wy,p:wp};
   const e=P.look(wy+fy*1.2,wp+fp*1.2,dt,P.turn*1.6);const ok=e<Math.max(.022,.42/l);const w=g.weapons.current;
   if(ok)P.hot=.15;P.hot=(P.hot??0)-dt;const semi=w==='summit'||w==='kestrel'||w==='rpg';P.aim=inp.mouse.has('ads')?(P.aim??0)+dt:0;const fire=semi?ok&&(w!=='summit'||P.aim>.4)&&g.frameNo%4===0:ok||P.hot>0;if(fire)inp.mouse.add('fire');else inp.mouse.delete('fire');
   if(l>(P.adsFrom??14)&&P.ads!==false)inp.mouse.add('ads');else inp.mouse.delete('ads')},
 free(yaw,y,len=70){const d=new V(-Math.sin(yaw),0,-Math.cos(yaw));const o=pl.position.clone().setY(Math.max(y,2));const h=g.physics.raycast(o,d,len,35);return h?h.distance:len},
 steer(dt){P.next-=dt;if(P.next<=0){P.next=.3;let best=-1e9,by=P.heading;const v=Math.atan2(-pl.velocity.x,-pl.velocity.z);const base=pl.speed>8&&!(P.up>0)?v:P.heading;for(let i=-9;i<=9;i++){const y=base+i*.17;const f=P.free(y,pl.position.y+1);const ex=pl.position.x-Math.sin(y)*Math.min(f,40),ez=pl.position.z-Math.cos(y)*Math.min(f,40);const out=Math.max(0,Math.hypot(ex,ez)-P.ring);let s=f*.8-Math.abs(i)*2.2-out*2.5;if(P.goal){const ga=Math.atan2(-(P.goal.x-pl.position.x),-(P.goal.z-pl.position.z));s-=Math.abs(Math.atan2(Math.sin(y-ga),Math.cos(y-ga)))*18}if(s>best){best=s;by=y}}P.heading=by}},
 hooks(dt){const z=g.zip,on=z.attached>0,y=pl.position.y-(P.floor??0);P.hookOn-=dt;P.hookOff-=dt;const close=z.hooks.some(h=>h.state==='latched'&&h.anchor.distanceTo(pl.chest)<9);
   const down=inp.keys.has('KeyQ')||inp.keys.has('KeyE');if(down&&(P.hookOn<=0||close)){P.key('KeyQ',false);P.key('KeyE',false);P.hookOff=.22+Math.min(.5,pl.speed/90);if(pl.gas>=1&&pl.airborne&&pl.velocity.y<7&&P.gasOk!==false)P.tap('Space')}
   else if(!down&&P.hookOff<=0&&y<(P.top??34)){const [a,b]=z.hooks;if(a.target&&b.target&&P.n++%3!==2){P.key('KeyQ',true);P.key('KeyE',true)}else if(a.target&&(!b.target||Math.random()<.5))P.key('KeyQ',true);else if(b.target)P.key('KeyE',true);P.hookOn=.95;P.hookOff=0}},n:0,
 fly(dt){P.stuck=pl.speed<3?(P.stuck??0)+dt:0;if(P.stuck>.7){P.heading+=2.2+Math.random()*1.6;P.next=1.1;P.up=.9;P.stuck=-.6}P.up=(P.up??0)-dt;P.steer(dt);const y=pl.position.y-(P.floor??0);const pitch=P.up>0?.75:y<7?.42:y<14?.26:y<24?.08:-.12;P.look(P.heading,pitch,dt,6);P.key('KeyW',true);P.key('ShiftLeft',true);P.hooks(dt)},
 idle(dt){},
 put(b,x,y,z){const at=new V(x,y,z);b.body.teleport(at);b.pos.copy(at);b.prev.copy(at);b.vel.set(0,0,0);b.protect=0},
 me(x,y,z,yaw,pitch=0){pl.position.set(x,y,z);pl.prev.copy(pl.position);pl.body.teleport(pl.position);pl.velocity.set(0,0,0);pl.yaw=yaw;pl.pitch=pitch;pl.protect=0;P.heading=yaw},
 // The longest open street: where it starts, its way, and how long it is.
 street(min=35,max=70,test=null){let best=null;for(const o of g.district.nav.open()){if(Math.hypot(o.x,o.z)>58)continue;for(let a=0;a<16;a++){const y=a*.3927,d=new V(-Math.sin(y),0,-Math.cos(y));let w=99;for(const s of [-2.2,0,2.2]){const h=g.physics.raycast(new V(o.x+d.z*s,1.4,o.z-d.x*s),d,max,3);w=Math.min(w,h?h.distance:max)}if(w<min)continue;const up=g.physics.raycast(new V(o.x,1.5,o.z),new V(0,1,0),30,1);const q=w+(up?-15:0)-Math.hypot(o.x+d.x*w/2,o.z+d.z*w/2)*.3+(test?test(o,y,w):0);if(!best||q>best.q)best={x:o.x,z:o.z,yaw:y,len:w,d,q}}}return best},
 tick(dt){for(const [c,n] of P.tapAt){if(n<=0){P.key(c,false);P.tapAt.delete(c)}else P.tapAt.set(c,n-1)}g.frameNo=(g.frameNo??0)+1;
   if(!pl.alive){inp.mouse.clear();return}
   if(P.mode==='fly'){inp.mouse.clear();P.fly(dt)}
   else if(P.mode==='hunt'){const b=P.target=P.choose();if(b){if(!pl.airborne||pl.speed<6){P.key('KeyW',false);P.key(P.g.frameNo%90<45?'KeyA':'KeyD',true);P.key(P.g.frameNo%90<45?'KeyD':'KeyA',false)}P.shoot(b,dt);if(pl.airborne&&pl.position.y<9&&pl.gas>=1&&g.frameNo%20===0)P.tap('Space')}else{P.key('KeyA',false);P.key('KeyD',false);inp.mouse.clear();P.fly(dt)}
     const c=g.weapons.ammo??null;if(!b&&g.weapons.magazine?.()<12)P.tap('KeyR')}}
};return P};
