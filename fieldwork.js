const $=s=>document.querySelector(s);
const map=$('#terrain'),ctx=map.getContext('2d'),pins=[...document.querySelectorAll('.pin')];
const stops=[
 {lon:88.39,lat:22.91,name:'Hooghly record audit',tag:'01 · HISTORICAL RECORDS',fact:'Compare 162 schedules from two releases. A change in the recorded entries gives you a lead to investigate, not a ruling on ownership.',q:'A plot is flagged after comparing the two releases. What do you do next?',options:['Check the original notices for both releases','Treat the latest entry as proof of ownership'],right:0,success:'Checkpoint cleared. A flag tells you where to look, not who owns the land.',wrong:'Not quite. Compare the source notices before drawing a conclusion.'},
 {lon:88.11,lat:22.31,name:'Falta site planner',tag:'02 · MODELED SCENARIO',fact:'The planner tests eight minimal five-acre options on an industrial park schematic. The park is real. Check costs, pass probabilities and availability are not verified.',q:'The simulation clears a five-acre route. What has it shown?',options:['The parcels are available to purchase','One modeled option passed the scenario checks'],right:1,success:'Checkpoint cleared. The planner evaluates a scenario, not an actual sale.',wrong:'The chart does not establish availability. Try the other interpretation.'}
];
let selected=-1,angle=-.28,zoom=1,focus=false,W=0,H=0,frame=0,drag=null;
let completed=[];
try{const saved=JSON.parse(localStorage.getItem('indica-fieldwork-v1')||'[]');if(Array.isArray(saved)) completed=[...new Set(saved.filter(x=>x===0||x===1))]}catch{}
function progress(){
 $('#count').textContent=completed.length+' / 2';
 document.querySelectorAll('#segments i').forEach((x,i)=>x.classList.toggle('on',i<completed.length));
 document.querySelectorAll('.missions button').forEach((b,i)=>b.querySelector('.check').textContent=completed.includes(i)?'✓':'↗');
}
function mission(i){
 selected=i;
 document.querySelectorAll('[data-mission]').forEach(b=>{
 const active=Number(b.dataset.mission)===i;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));
 });
 const a=stops[i];const b=$('#brief');
 b.innerHTML='<span class="brief-tag">'+a.tag+'</span><p>'+a.fact+'</p><p><strong>'+a.q+'</strong></p>'+a.options.map((v,j)=>'<button class="answer" data-answer="'+j+'">'+v+'</button>').join('')+'<p id="feedback" role="status">'+(completed.includes(i)?a.success:'')+'</p><a href="Indica-Atlas-v2.html">Open original experiment ↗</a>';
 b.querySelectorAll('.answer').forEach(el=>el.onclick=()=>{
 const correct=Number(el.dataset.answer)===a.right;
 if(correct&&!completed.includes(i)){completed.push(i);try{localStorage.setItem('indica-fieldwork-v1',JSON.stringify(completed))}catch{}}
 $('#feedback').textContent=correct?a.success:a.wrong;$('#feedback').style.color=correct?'var(--mint)':'var(--amber)';progress();
 });
}
function schedule(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;paint()})}
function color(z){
 if(z>4500)return '#efead7';
 if(z>2700)return '#c9bc9d';
 if(z>1500)return '#a7a675';
 if(z>720)return '#719452';
 if(z>220)return '#78a65c';
 if(z>30)return '#83b46c';
 return '#65a983';
}
function paint(){
 if(!W||!H)return;
 const s=(focus?Math.min(W/11,H/8):Math.min(W/36,H/31))*zoom;
 const cos=Math.cos(angle),sin=Math.sin(angle),tilt=.70;
 const center=focus?[88.22,22.55]:[82.1,22.5];
 function p(x,y,z=0){
  const a=(x-center[0])*.93,b=center[1]-y;
  return [W*.5+(a*cos-b*sin)*s,H*.48+(a*sin+b*cos)*s*tilt-z*s];
 }
 function poly(points,fill,stroke){
  ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
  if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=.55;ctx.stroke()}
 }
 function seam(a,b){ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()}
 function rise(z){return Math.max(0,z)*.00042}
 ctx.clearRect(0,0,W,H);
 const grid=focus?1:3;ctx.strokeStyle='#9ab9d224';ctx.lineWidth=.65;
 for(let i=68;i<=100;i+=grid)seam(p(i,5,-.8),p(i,39,-.8));
 for(let i=6;i<=39;i+=grid)seam(p(67,i,-.8),p(100,i,-.8));
 const drawn=[];
 for(const [i,j,z] of terrain){
  const x=67+i*.38,y=6+j*.38;
  if(focus&&(Math.abs(x-center[0])>11||Math.abs(y-center[1])>10))continue;
  const origin=p(x,y);
  if(origin[0]<-125||origin[1]<-160||origin[0]>W+125||origin[1]>H+160)continue;
  drawn.push([origin[1],x,y,z,i,j]);
 }
 drawn.sort((a,b)=>a[0]-b[0]);
 for(const [,x,y,z,i,j] of drawn){
  const q=.194,h=rise(z);
  const c=[[x-q,y+q],[x+q,y+q],[x+q,y-q],[x-q,y-q]];
  const top=c.map(t=>p(...t,h)),bottom=c.map(t=>p(...t,-.54));
  for(let e=0;e<4;e++){const k=(e+1)%4;if(top[e][0]>top[k][0])poly([top[e],top[k],bottom[k],bottom[e]],e%2?'#624937':'#8b6449')}
  const hsh=(i*31+j*17)%13;
  poly(top,color(z),'#233b292a');
  if(hsh===3&&z>65&&z<1450&&s>=8){
   const a=p(x,y,h),b=p(x,y,h+.22),r=Math.max(.8,s*.079);
   poly([[a[0]-r,a[1]],[b[0],b[1]],[a[0]+r,a[1]],[a[0],a[1]+r]],'#315b44');
   poly([[a[0]-r,a[1]],[b[0],b[1]],[a[0],a[1]+r]],'#4c7951');
  }
 }
 stops.forEach((m,i)=>{
  const [x,y]=p(m.lon,m.lat,.04);
  const labelX=x+(i===0?-24:24),labelY=y+(i===0?-16:7);
  ctx.strokeStyle=i===0?'#d6ffc9':'#ffe4b2';ctx.lineWidth=1;
  seam([x,y],[labelX,labelY]);ctx.beginPath();ctx.arc(x,y,2.2,0,6.29);ctx.fillStyle=ctx.strokeStyle;ctx.fill();
  pins[i].style.left=labelX+'px';pins[i].style.top=labelY+'px';
  pins[i].hidden=labelX<18||labelX>W-18||labelY<100||labelY>H-55;
 });
}
function camera(action){
 if(action==='left')angle-=.35;
 if(action==='right')angle+=.35;
 if(action==='in')zoom=Math.min(2.5,zoom*1.23);
 if(action==='out')zoom=Math.max(.55,zoom/1.23);
 if(action==='reset'){angle=-.28;zoom=1;focus=false}
 $('#viewname').textContent=focus?'WEST BENGAL':'INDIA';
 $('#region').firstChild.nodeValue=focus?'Back to India ':'Focus West Bengal ';
 schedule();
}
document.querySelectorAll('[data-mission]').forEach(b=>b.onclick=()=>mission(Number(b.dataset.mission)));
document.querySelectorAll('[data-camera]').forEach(b=>b.onclick=()=>camera(b.dataset.camera));
$('#region').onclick=()=>{focus=!focus;zoom=1;angle=focus?-.10:-.28;camera('focus')};
map.onpointerdown=e=>{if(e.button!==0)return;drag={x:e.clientX,angle};map.setPointerCapture(e.pointerId)};
map.onpointermove=e=>{if(drag){angle=drag.angle+(e.clientX-drag.x)*.009;schedule()}};
map.onpointerup=map.onpointercancel=()=>{drag=null};
map.addEventListener('wheel',e=>{e.preventDefault();camera(e.deltaY>0?'out':'in')},{passive:false});
new ResizeObserver(()=>{const r=map.getBoundingClientRect();W=r.width;H=r.height;const d=Math.min(2,devicePixelRatio||1);map.width=Math.round(W*d);map.height=Math.round(H*d);ctx.setTransform(d,0,0,d,0,0);schedule()}).observe(map);
progress();
