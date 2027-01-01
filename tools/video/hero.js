// Cinematic help: the player seen from outside, cameras, titles that stand in the world, true slow motion.
window.makeHero=async()=>{const g=sabit,pl=g.player;
const url=performance.getEntriesByType('resource').map(r=>r.name).find(n=>/deps\/three\.js/.test(n));
const [T,{BotModel},{TEAMS},{WeaponModelFactory}]=await Promise.all([import(url),import('/src/ai/BotModel.ts'),import('/src/game/Match.ts'),import('/src/weapons/WeaponModelFactory.ts')]);
const V=T.Vector3,up=new V(0,1,0);let me=null,body=pl.yaw;
const H=window.HERO={T,eye:new V(),aim:new V(),fresh:true,shown:true,
 on(){me=new BotModel('raider',TEAMS[0]);me.giveLauncher();g.engine.scene.add(me.root);g.engine.registerScene();g.zip.muzzle=(i,out)=>out.copy(me.lineStart(i))},
 pose(dt,alpha=1){if(!me)return;me.root.visible=H.shown;const at=pl.prev.clone().lerp(pl.position,alpha),v=pl.velocity,on=g.zip.attached>0;
  const want=pl.airborne&&pl.speed>5&&!g.input.mouse.has('fire')&&!H.still?Math.atan2(-v.x,-v.z):pl.yaw;body+=Math.atan2(Math.sin(want-body),Math.cos(want-body))*(1-Math.exp(-7*dt));
  me.root.position.copy(at);me.root.rotation.y=body;const w=g.weapons.current,tube=w==='rpg';me.shoulder(tube,true);if(!tube)me.weapon.geometry=WeaponModelFactory.botWeapon(w);const s=Math.sin(body),c=Math.cos(body);
  me.animate(dt,{speed:Math.hypot(v.x,v.z),strafe:v.x*c-v.z*s,forward:-(v.x*s+v.z*c),climb:v.y,crouch:0,pitch:H.still?0:pl.pitch,airborne:pl.airborne,firing:+g.input.mouse.has('fire'),aim:H.still?0:1,zip:+on});
  me.look(g.engine.camera.position.distanceTo(at));me.root.updateMatrixWorld();H.at=at;return at},
 clear(at,eye){const d=eye.clone().sub(at),l=d.length();const h=g.physics.raycast(at,d.divideScalar(l),l+.4,3);return h?at.clone().addScaledVector(d,Math.max(.7,h.distance-.4)):eye},
 // Around the player: back, side and height in metres, seen along the way of flight.
 follow(cam,dt,{back=4.2,side=1.1,high=.9,k=5,roll=.35,fov=62,ahead=3,spin=0}={}){const at=H.pose(dt,1).clone();at.y+=1.1;const v=pl.velocity;const a=body+spin;const f=new V(-Math.sin(a),0,-Math.cos(a)),r=new V(-f.z,0,f.x);
  const eye=at.clone().addScaledVector(f,-back).addScaledVector(r,side);eye.y+=high-Math.max(-2,Math.min(2,v.y*.09));const aim=at.clone().addScaledVector(f,spin?0:ahead);aim.y+=v.y*.04;
  if(H.fresh){H.eye.copy(eye);H.aim.copy(aim);H.last=at.clone();H.fresh=false;H.roll=0}else{const m=at.clone().sub(H.last);H.eye.add(m);H.aim.add(m);H.last.copy(at);const e=1-Math.exp(-k*dt);H.eye.lerp(eye,e);H.aim.lerp(aim,e)}
  const turn=Math.atan2(Math.sin(a-(H.a??a)),Math.cos(a-(H.a??a)))/Math.max(dt,1e-4);H.a=a;H.roll+=(Math.max(-.5,Math.min(.5,turn*roll*.35))-H.roll)*(1-Math.exp(-3*dt));
  cam.position.copy(H.clear(at,H.eye));cam.up.copy(up);cam.lookAt(H.aim);cam.rotateZ(H.roll);return fov},
 // A flight through points, looking at other points. k runs 0..1.
 path(cam,eyes,aims,k,fov=45,roll=0){const e=k<=0?0:k>=1?1:k;const c=p=>p.length<2?p[0].clone():new T.CatmullRomCurve3(p).getPoint(e);cam.position.copy(c(eyes));cam.up.copy(up);cam.lookAt(c(aims));cam.rotateZ(roll);return fov},
 ease:k=>k<=0?0:k>=1?1:k*k*(3-2*k),
 park(){pl.protect=1e9;const keep=pl.update?.bind(pl);H.shown=false;H.parked=true},
 sign(text,at,yaw,height,color='#f5c628'){const c=document.createElement('canvas'),x=c.getContext('2d');const f="italic 900 300px Inter, 'Arial Black', sans-serif";x.font=f;c.width=Math.ceil(x.measureText(text).width)+120;c.height=380;x.font=f;x.textBaseline='middle';x.lineJoin='round';x.lineWidth=34;x.strokeStyle='#7d1512';x.strokeText(text,55,200);x.fillStyle=color;x.fillText(text,55,200);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;
  const m=new T.Mesh(new T.PlaneGeometry(height*c.width/c.height,height),new T.MeshBasicMaterial({map:t,alphaTest:.5,side:T.DoubleSide,fog:false}));m.position.copy(at);m.rotation.y=yaw;g.engine.scene.add(m);return m}};
return H};
