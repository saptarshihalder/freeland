/* Two deliberately separate experiments: replay observed releases and simulate a site. */
(function(){
  const info=db.replay
  const methods=[['update','Adaptive · by mouza','best'],['file','Original file order','ref'],['shuffle','Random review',''],['entries','Most entries first',''],['updateEntries','Adaptive · most entries first',''],['neighbours','Adaptive · nearby pages','']]
  const events=info.examples.map(([src,p])=>pidx.get(src+'-'+p))
  const two=v=>v.toFixed(2)
  const number=v=>String(+v.toFixed(2))
  const bar=(name,n,max,paint='',ending='')=>`<div class="measure ${paint}"><span>${name}</span><b>${number(n)}${ending}</b><div class="rail"><div style="width:${100*n/max}%"></div></div></div>`
  const openRecord=e=>{reset('',e.mouza,e.plot);page('audit')}
  const short=e=>esc(names(e.mouza))+' · '+esc(e.plot)
  function budget(){
    const k=+$('#budget').value,idx=k-1
    $('#budgetN').textContent=k
    $('#budgetBar').innerHTML=methods.map(([key,label,color])=>bar(label,info.scores[key].mean[idx],23,color)).join('')
    const a=info.scores.update
    $('#caption').innerHTML=`Mean changes found out of 23. With ${k} ${k===1?'check':'checks'}, the adaptive queue found <b>${number(a.mean[idx])}</b> on average. The 10th and 90th percentiles were ${a.lo[idx]} and ${a.hi[idx]} across tie orders. This range describes replay variation on one dataset.`
    $('#robustness').textContent='A sensitivity test removed Madhusudanpur, where all six pairs changed. At 40 checks, the adaptive average fell to '+two(info.sensitivity.update.at40)+' of 17. Random review found '+two(info.sensitivity.shuffle.at40)+' and file order found '+number(info.sensitivity.file.at40)+'. A fresh district could behave differently.'
  }
  $('#budget').oninput=budget
  let pos=0
  const trace=info.scores.update.trace
  function replay(){
    const checked=trace.slice(0,pos)
    const count=checked.reduce((n,k)=>n+info.labels[k],0)
    $('#stepN').textContent=pos+' / 162 checked'
    if(pos<trace.length){
      const k=trace[pos],e=events[k],v=e.versions[0]
      const local=checked.filter(i=>events[i].mouza===e.mouza)
      const hits=local.reduce((n,i)=>n+info.labels[i],0)
      $('#nextNotice').innerHTML=`<div class="answer decision"><div class="kicker">Next notice · February, page ${v.page}</div><h2 style="margin-top:6px">${short(e)}</h2><p>${v.entries} printed ${v.entries===1?'entry':'entries'} · ${fmt(+v.area)} acres</p><p class="small">${local.length?hits+' changes in '+local.length+' earlier checks here.':'This mouza has no checked records yet.'} Queue score &nbsp; ${hits+1} / ${local.length+2}</p></div>`
    }else $('#nextNotice').innerHTML='<div class="answer decision"><h2>Review complete</h2>All 23 changes have been identified.</div>'
    $('#reveal').disabled=pos===trace.length
    $('#replayReset').disabled=!pos
    const out=$('#lastResult')
    if(pos){
      const k=checked.at(-1),e=events[k]
      out.innerHTML=`<p><b>${short(e)}</b></p><p>${info.labels[k]?'The distribution changed by at least '+fmt(e.delta/100)+' percentage points.':'The printed share distribution stayed the same.'}</p><button id="seePair" class="pill">Inspect both releases</button>`
      $('#seePair').onclick=()=>openRecord(e)
    }else out.innerHTML='Reveal the result to update the score for this mouza. The next record is chosen using only results revealed so far.'
    $('#trace').innerHTML=`<div class="line small" style="margin-bottom:9px"><b>${count} of 23 changes found</b><span class="muted">${pos?'Most recent first':'No checks yet'}</span></div>`
    for(const k of checked.slice(-4).reverse()){
      const button=document.createElement('button')
      button.className='tinyrow'
      button.innerHTML=`<span>${short(events[k])}</span><span class="badge ${info.labels[k]?'warn':''}">${info.labels[k]?'Changed':'Same shares'}</span>`
      button.onclick=()=>openRecord(events[k])
      $('#trace').append(button)
    }
  }
  for(const e of events.filter(e=>e.flags.includes('Name field'))){
    const b=document.createElement('button')
    b.innerHTML=short(e); b.className='pill';b.onclick=()=>openRecord(e)
    $('#labelExamples').append(b)
  }
  $('#reveal').onclick=()=>{pos++;replay()}
  $('#replayReset').onclick=()=>{pos=0;replay()}
  budget();replay()
  let graph=null,policy=null,currentGraph='',steps=[],selection=null
  const settings=['#baseRate','#spread','#caseSelect']
  function initialize(){
    const preset=$('#caseSelect').value,p=+$('#baseRate').value,r=+$('#spread').value
    const spec=preset==='mixed'?'F6 has a 35% pass chance and costs 3 units. H14 has a 55% chance and costs 2.':preset==='shared'?'Every site requires one common sheet to pass. Its check costs 2 units with a 65% chance of passing.':'Every plot uses the rate above.'
    $('#caseNote').textContent='Falta, Sector V · Five-acre simulation. '+spec+' Standard checks cost one unit. Probabilities are invented. Changing inputs resets the run.'
    const topology=preset==='shared'?'shared':'equal'
    if(!graph||topology!==currentGraph){
      graph=reviewCase(engine,topology)
      currentGraph=topology
    }
    for(const c of graph.checks){
      if(c.id==='Sheet')continue
      c.p=p;c.cost=1
      if(preset==='mixed'&&c.id==='F6'){c.p=.35;c.cost=3}
      if(preset==='mixed'&&c.id==='H14'){c.p=.55;c.cost=2}
    }
    policy=graph.solve(r)
    const f=graph.fixed(),q=graph.priority()
    steps=[];selection=null
    draw()
    const max=Math.max(f.cost,q.cost,policy.nominal)
    $('#decisionBench').innerHTML=bar('Best fixed order',f.cost,max,'')+bar('Best priority list with skips',q.cost,max,'ref')+bar('Adaptive order',policy.nominal,max,'best')
    function compare(base){
      const v=100*(1-policy.nominal/base)
      return Math.abs(v)<.05?'ties':`costs ${Math.abs(v).toFixed(1)}% ${v>0?'less than':'more than'}`
    }
    $('#savings').textContent=`Expected cost in units. Under these assumptions the adaptive policy ${compare(f.cost)} the best fixed order and ${compare(q.cost)} the best priority list with skips. ${r?'Under adverse probabilities its upper expected cost is '+two(policy.cost)+' units.':''}`
    $('#orders').textContent='Fixed order · '+f.order.join(' → ')+'. Priority order · '+q.order.join(' → ')+'.'
  }
  function draw(){
    let pass=0,fail=0,spent=0
    for(const s of steps){if(s.ok)pass|=graph.bit(s.id);else fail|=graph.bit(s.id);spent+=s.cost}
    const r=+$('#spread').value
    const state=policy.at(pass,fail),end=graph.proof(pass,fail)
    const live=end.kind==='open'
    const picked=state.choices.find(x=>x.id===selection)||state.choices[0]
    selection=picked?.id
    const box=$('#decision')
    $('#actionRow').hidden=!live
    $('#ranking').hidden=!live
    $('#remaining').textContent=steps.length+' checked · '+spent+' units spent'
    $('#undoStep').disabled=!steps.length;$('#clearStep').disabled=!steps.length
    $('#historyTrail').innerHTML=steps.map(s=>`<span class="badge ${s.ok?'yes':'warn'}">${s.id} · ${s.ok?'passed':'failed'}</span>`).join('')
    if(live){
      const c=picked
      box.innerHTML=`<h2>Check ${c.id==='Sheet'?'the shared sheet':c.id}</h2><p>${c.recommended?'Lowest expected cost'+(r?' under adverse probabilities':''):'Your alternative'} · ${two(c.worst)} units remaining, including this check.</p><p class="small">Check cost ${c.cost} · ${Math.max(0,Math.round(100*(c.p-r)))}${r?'–'+Math.min(100,Math.round(100*(c.p+r))):''}% chance of passing.<br>After a pass, ${two(c.yes)} more units expected. After a failure, ${two(c.no)}.</p>`
      $('#costs').innerHTML=state.choices.map(x=>`<div class="tinyrow"><button data-check="${x.id}" ${x.id===selection?'disabled':''}>${x.id}${x.recommended?' · recommended':''}</button><b>${two(x.worst)} units</b></div>`).join('')
      for(const btn of all('#costs button'))btn.onclick=()=>{selection=btn.dataset.check;draw()}
      function answer(ok){steps.push({id:c.id,cost:c.cost,ok});selection=null;draw()}
      $('#passed').onclick=()=>answer(true);$('#failed').onclick=()=>answer(false)
    }else if(end.kind==='yes'){
      box.innerHTML=`<h2>One site passes</h2><p>${end.checks.join(' + ')} · ${fmt(graph.sites[end.site].area/1000)} acres.</p><p class="small">All required checks for this simulated option passed. You can stop here.</p>`
    }else{
      box.innerHTML=`<h2>All eight options fail</h2><p>${end.checks.join(' + ')}.</p><p class="small">This is a smallest set of observed failures that rules out every option in the diagram.</p>`
    }
    $('#branches').innerHTML=graph.sites.map((s,j)=>{
      const result=s.ids.map(k=>`<span class="${pass&graph.bit(k)?'yes':fail&graph.bit(k)?'no':selection===k?'maybe':''}">${k}</span>`).join('')
      return `<div class="route ${graph.masks[j]&fail?'closed':''}"><div>${result}</div><b>${fmt(s.area/1000)} ac</b></div>`
    }).join('')
  }
  $('#openPlan').onclick=()=>$('#demo').click()
  $('#undoStep').onclick=()=>{steps.pop();selection=null;draw()}
  $('#clearStep').onclick=()=>{steps=[];selection=null;draw()}
  function configure(){
    $('#decision').textContent='Comparing possible orders…'
    for(const sel of settings)$(sel).disabled=true
    $('#actionRow').hidden=true
    $('#undoStep').disabled=true;$('#clearStep').disabled=true
    $('#ranking').hidden=true
    setTimeout(()=>{try{initialize()}finally{for(const sel of settings)$(sel).disabled=false}},24)
  }
  for(const s of settings)$(s).onchange=configure
  const historyIntro=$('#reviewIntro').textContent
  function toggle(sim){
    $('#choiceBox').hidden=!sim
    $('#historyBox').hidden=sim
    $('#historical').setAttribute('aria-pressed',String(!sim))
    $('#simulate').setAttribute('aria-pressed',String(sim))
    $('#reviewTag').textContent=sim?'Falta  /  Simulation':'Hooghly  /  Historical data'
    $('#reviewIntro').textContent=sim?'Try to find one connected five-acre site or rule out all eight. Pass or fail a hypothetical check to see which question matters next.':historyIntro
    if(sim&&!graph&&!$('#caseSelect').disabled)configure()
  }
  $('#historical').onclick=()=>toggle(false)
  $('#simulate').onclick=()=>toggle(true)
})();
