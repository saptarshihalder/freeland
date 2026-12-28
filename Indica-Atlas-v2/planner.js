/* Exact subset recurrences. Only the small illustrated blocks are enumerated. */
function createPlanner(data){
  const price = id=>data.lots[id][0]
  const bits = function*(m){while(m){const b=m&-m;yield 31-Math.clz32(b);m^=b}}
  const order=(a,b)=>a.ids.length-b.ids.length||a.area-b.area||a.ids.join(',').localeCompare(b.ids.join(','),'en')
  const blocks=data.blocks.map((grid,index)=>{
    const ids=grid.flat(),n=ids.length,adj=Array(n).fill(0)
    if(n>16)throw Error('Use a sparse graph solver for blocks over 16 plots.')
    grid.forEach((row,r)=>row.forEach((id,c)=>{
      const j=ids.indexOf(id)
      for(const u of [row[c-1],row[c+1],grid[r-1]?.[c],grid[r+1]?.[c]]){
        if(u)adj[j]|=1<<ids.indexOf(u)
      }
    }))
    const subs=[]
    for(let mask=0;mask<1<<n;mask++){
      let rest=mask,largest=0
      const members=[...bits(mask)].map(i=>ids[i]),area=members.reduce((a,i)=>a+price(i),0)
      while(rest){
        let frontier=rest&-rest,total=0
        while(frontier){
          const b=frontier&-frontier,i=31-Math.clz32(b)
          rest^=b;total+=price(ids[i]);frontier=(frontier|adj[i])&rest
        }
        largest=Math.max(largest,total)
      }
      subs.push({mask,index,ids:members,area,largest,connected:largest===area})
    }
    return {ids,adj,subs}
  })
  const covered=blocks.flatMap(b=>b.ids)
  if(new Set(covered).size!==covered.length||covered.length!==Object.keys(data.lots).filter(i=>data.lots[i].length&&!data.partial.includes(i)).length||covered.some(i=>data.partial.includes(i)||data.lots[i].length!==1||!(price(i)>0)))throw Error('Invalid transcription')
  function plan(target,k=1,mode='plot',excluded=[]){
    if(!Number.isInteger(target)||target<=0||!Number.isInteger(k)||k<0||!['plot','block','source'].includes(mode))throw Error('Invalid question')
    const goal=k+1, blocked=new Set(excluded), candidates=[]
    let dp=[{ids:[],area:0,cut:0,witness:[]}],maxCut=0
    for(const block of blocks){
      const {ids,subs}=block
      let allowed=0
      ids.forEach((id,i)=>{if(!blocked.has(id))allowed|=1<<i})
      const cuts=[],wits=[],choices=[]
      for(const s of subs){
        const m=s.mask
        if((allowed&m)!==m)continue
        const viable=s.largest>=target
        let cut=0,w=[]
        if(viable){
          if(mode==='plot'){
            cut=Infinity
            for(const i of bits(m)){
              const child=m^(1<<i)
              if(cuts[child]+1<cut){cut=cuts[child]+1;w=[ids[i],...wits[child]]}
            }
          }else{cut=1;w=[s.index]}
          if(s.connected&&[...bits(m)].every(i=>subs[m^(1<<i)].largest<target))candidates.push(s)
        }
        cuts[m]=cut; wits[m]=w
        const option={ids:s.ids,area:s.area,cut,witness:w}
        if(!choices[cut]||order(option,choices[cut])<0)choices[cut]=option
      }
      maxCut+=cuts[allowed]
      let next=[]
      dp.forEach(a=>choices.forEach(b=>{
        const c={ids:[...a.ids,...b.ids],area:a.area+b.area,cut:a.cut+b.cut,witness:[...a.witness,...b.witness]}
        const j=Math.min(goal,c.cut)
        if(!next[j]||order(c,next[j])<0)next[j]=c
      }))
      dp=next
    }
    if(mode==='source'){maxCut=Math.min(1,maxCut);if(k)dp[goal]=null;else if(dp[goal])dp[goal].witness=['source']}
    candidates.sort(order)
    const choice=dp[goal]||null
    const sites=choice?candidates.filter(s=>s.ids.every(i=>choice.ids.includes(i))):[]
    return {choice,sites,maxCut,candidates}
  }
  function remove(sites,mode,losses){
    return sites.filter(s=>mode==='source'?!losses.length:mode==='block'?!losses.includes(s.index):s.ids.every(i=>!losses.includes(i)))
  }
  return {blocks,plan,remove}
}
if(typeof module!=='undefined')module.exports=createPlanner
