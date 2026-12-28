/* Exact policies for a monotone list of candidate sites. No external dependencies. */
function decisionGraph(sites,checks) {
  const ids=checks.map(c=>c.id), n=ids.length
  if(n>18||n===0||new Set(ids).size!==n||!sites.length)throw Error('Expected 1 to 18 unique checks and a site.')
  const bit=id=>{
    const j=ids.indexOf(id)
    if(j<0)throw Error('Unknown check '+id)
    return 1<<j
  }
  const mask=xs=>xs.reduce((s,id)=>s|bit(id),0)
  const masks=sites.map(x=>mask(x.ids))
  const all=(1<<n)-1
  const list=m=>ids.filter((_,i)=>m&(1<<i))
  const index=b=>31-Math.clz32(b)
  function canonical(a) {
    // An unfinished site containing a smaller unfinished site is redundant.
    const result=[]
    for(let i=0;i<a.length;i++){
      const m=a[i]
      if(m===0)return [0]
      let dominated=false
      for(let j=0;j<a.length;j++){
        if(i===j)continue
        const u=a[j]
        if((m&u)===u&&(m!==u||j<i)){dominated=true;break}
      }
      if(!dominated)result.push(m)
    }
    return result.sort((a,b)=>a-b)
  }
  function residual(passed,failed) {
    if(passed&failed)throw Error('A check has two answers.')
    return canonical(masks.filter(m=>!(m&failed)).map(m=>m&~passed))
  }
  function proof(passed,failed) {
    const a=residual(passed,failed)
    if(a.length&&a[0]===0){
      const site=masks.findIndex(m=>(m&passed)===m)
      return {kind:'yes',site,checks:list(masks[site])}
    }
    if(a.length)return {kind:'open',checks:list(a.reduce((v,m)=>m|v,0))}
    let cover=list(failed)
    for(let s=failed;s;s=(s-1)&failed){
      if(masks.every(m=>m&s)){
        const t=list(s)
        if(t.length<cover.length)cover=t
      }
    }
    return {kind:'no',checks:cover}
  }
  // Memoize by the remaining minimal requirement sets, independent of answer order.
  const stateIds=new Map([['',0],['0',1]])
  const starts=[0,0,0],actions=[],plus=[],minus=[]
  function visit(a){
    const key=a.join(',')
    const existing=stateIds.get(key)
    if(existing!==undefined)return existing
    let todo=0
    for(const m of a)todo|=m
    const next=[]
    while(todo){
      const b=todo&-todo
      todo^=b
      const y=visit(canonical(a.map(m=>m&~b)))
      const z=visit(a.filter(m=>!(m&b)))
      next.push(index(b),y,z)
    }
    const id=starts.length-1
    for(let j=0;j<next.length;j+=3){
      actions.push(next[j]);plus.push(next[j+1]);minus.push(next[j+2])
    }
    starts.push(actions.length)
    stateIds.set(key,id)
    return id
  }
  const root=visit(canonical(masks))
  function solve(radius=0){
    if(!Number.isFinite(radius)||radius<0||radius>1||checks.some(c=>!Number.isFinite(c.p)||c.p<0||c.p>1||!Number.isFinite(c.cost)||c.cost<=0))throw Error('Invalid probabilities or costs.')
    const v=new Float64Array(root+1),nominal=new Float64Array(root+1)
    const best=new Int32Array(root+1).fill(-1), depth=new Uint8Array(root+1)
    const p=checks.map(c=>c.p),cost=checks.map(c=>c.cost)
    const low=p.map(x=>Math.max(0,x-radius)),high=p.map(x=>Math.min(1,x+radius))
    function worst(a){
      const j=actions[a],yes=v[plus[a]],no=v[minus[a]]
      const q=yes>no?high[j]:low[j]
      return cost[j]+q*yes+(1-q)*no
    }
    for(let s=2;s<=root;s++){
      let value=Infinity,choice=-1
      for(let a=starts[s];a<starts[s+1];a++){
        const val=worst(a)
        if(val<value-1e-11){value=val;choice=a}
      }
      const j=actions[choice]
      best[s]=choice;v[s]=value
      nominal[s]=cost[j]+p[j]*nominal[plus[choice]]+(1-p[j])*nominal[minus[choice]]
      depth[s]=1+Math.max(depth[plus[choice]],depth[minus[choice]])
    }
    function at(passed=0,failed=0) {
      const a=residual(passed,failed)
      const s=stateIds.get(a.join(','))
      if(s===undefined)throw Error('Unknown evidence state.')
      const choices=[]
      for(let t=starts[s];t<starts[s+1];t++){
        const j=actions[t]
        choices.push({id:ids[j],cost:cost[j],p:p[j],worst:worst(t),recommended:t===best[s],
          yes:v[plus[t]],no:v[minus[t]]})
      }
      choices.sort((a,b)=>Number(b.recommended)-Number(a.recommended)||a.worst-b.worst)
      return {cost:v[s],nominal:nominal[s],maxChecks:depth[s],next:choices[0]?.id,choices}
    }
    function run(truth) {
      let s=root,spent=0,queried=0
      while(s>1){
        const a=best[s],j=actions[a]
        queried|=1<<j;spent+=cost[j]
        s=(truth&(1<<j))?plus[a]:minus[a]
      }
      return {success:s===1,spent,queried}
    }
    return {at,run,states:root+1,cost:v[root],nominal:nominal[root]}
  }
  // Best fixed permutation with early exit. The output must be decided to stop.
  // The two transforms compute expected f(X intersect S) and f(X union complement S).
  function fixed(){
    const A=new Float64Array(all+1),B=new Float64Array(all+1)
    for(let m=0;m<=all;m++){
      for(const req of masks)if((m&req)===req){A[m]=B[m]=1;break}
    }
    for(let j=0;j<n;j++){
      const b=1<<j,p=checks[j].p
      for(let base=0;base<=all;base+=2*b)for(let r=base;r<base+b;r++){
        A[r+b]=(1-p)*A[r]+p*A[r+b]
        B[r]=(1-p)*B[r]+p*B[r+b]
      }
    }
    const d=new Float64Array(all+1),opt=new Uint8Array(all+1)
    const open=m=>Math.max(0,B[all^m]-A[m])
    for(let m=all-1;m>=0;m--){
      let left=all^m,value=Infinity
      const q=open(m)
      while(left){
        const b=left&-left,j=index(b)
        left^=b
        const a=checks[j].cost*q+d[m|b]
        if(a<value-1e-11){value=a;opt[m]=j}
      }
      d[m]=value
    }
    let m=0
    const order=[]
    while(m!==all){const j=opt[m];order.push(ids[j]);m|=1<<j}
    function evaluate(seq){
      if(seq.length!==n||mask(seq)!==all)throw Error('Expected a permutation.')
      let s=0,total=0
      for(const id of seq){total+=checks[ids.indexOf(id)].cost*open(s);s|=bit(id)}
      return total
    }
    // Another control follows a priority list but skips checks rendered irrelevant.
    function skip(seq){
      if(seq.length!==n||mask(seq)!==all)throw Error('Expected a permutation.')
      const rank=ids.map(id=>seq.indexOf(id)),val=new Float64Array(root+1)
      for(let s=2;s<=root;s++){
        let a=starts[s]
        for(let k=a+1;k<starts[s+1];k++)if(rank[actions[k]]<rank[actions[a]])a=k
        const c=checks[actions[a]]
        val[s]=c.cost+c.p*val[plus[a]]+(1-c.p)*val[minus[a]]
      }
      return val[root]
    }
    return {cost:d[0],order,evaluate,skip,success:A[all],open}
  }
  // Optimal priority list with free skips. A queried bit costs money iff the
  // restricted monotone function still depends on it at its position in the list.
  // Common AND gates can sit above otherwise independent OR components.
  function priority(){
    const shared=masks.reduce((v,m)=>v&m,all)
    const terms=canonical(masks.map(m=>m&~shared))
    if(terms.includes(0)&&shared!==all)throw Error('Remove variables absent from all minimal alternatives.')
    let left=terms.reduce((v,m)=>v|m,0)
    if((shared|left)!==all)throw Error('Every variable must occur in a minimal alternative.')
    const components=[]
    while(left){
      let support=left&-left,prev
      do{
        prev=support
        for(const t of terms)if(t&support)support|=t
      }while(prev!==support)
      const vec=[]
      for(let k=0;k<n;k++)if(support&(1<<k))vec.push(k)
      if(vec.length>10)throw Error('Split priority components above 10 checks.')
      const tables=new Map()
      for(let checked=support;;checked=(checked-1)&support){
        let possible=0,yes=0
        const relevant=new Float64Array(n)
        for(let pass=checked;;pass=(pass-1)&checked){
          let prob=1
          for(const j of vec)if(checked&(1<<j))prob*=(pass&(1<<j))?checks[j].p:1-checks[j].p
          const live=canonical(terms.filter(m=>(m&support)&&!(m&(checked^pass))).map(m=>m&~pass))
          if(live.length){
            possible+=prob
            if(live[0]===0)yes+=prob
            let use=live.reduce((a,b)=>a|b,0)
            while(use){const b=use&-use;use^=b;relevant[index(b)]+=prob}
          }
          if(!pass)break
        }
        tables.set(checked,{possible,yes,relevant})
        if(!checked)break
      }
      components.push({support,tables,vec})
      left&=~support
    }
    const val=new Float64Array(all+1),next=new Uint8Array(all+1)
    const local=Array(components.length)
    for(let m=all-1;m>=0;m--){
      let prev=shared&m,alive=1
      while(prev){
        const b=prev&-prev
        alive*=checks[index(b)].p;prev^=b
      }
      let impossible=components.length?1:0
      for(let i=0;i<components.length;i++){
        const group=components[i]
        local[i]=group.tables.get(m&group.support)
        impossible*=Math.max(0,1-local[i].possible)
      }
      let best=Infinity
      for(let other=shared&~m;other;other&=other-1){
        const j=index(other&-other)
        const value=val[m|(1<<j)]+alive*(1-impossible)*checks[j].cost
        if(value<best-1e-11){best=value;next[m]=j}
      }
      for(let i=0;i<components.length;i++){
        let otherOpen=alive
        for(let k=0;k<components.length;k++)if(i!==k)otherOpen*=Math.max(0,1-local[k].yes)
        for(const j of components[i].vec){
          if(m&(1<<j))continue
          const value=val[m|(1<<j)]+otherOpen*local[i].relevant[j]*checks[j].cost
          if(value<best-1e-11){best=value;next[m]=j}
        }
      }
      val[m]=best
    }
    const order=[]
    for(let m=0;m!==all;){const j=next[m];m|=1<<j;order.push(ids[j])}
    return {cost:val[0],order}
  }
  return {ids,sites,checks,mask,masks,bit,list,proof,solve,fixed,priority,root,all}
}

function reviewCase(planner,scenario='equal') {
  const sites=planner.plan(5000,0).candidates.map(c=>({ids:c.ids.slice(),area:c.area}))
  const ids=[...new Set(sites.flatMap(c=>c.ids))].sort((a,b)=>a[0].localeCompare(b[0])||Number(a.slice(1))-Number(b.slice(1)))
  const checks=ids.map(id=>({id,cost:1,p:.7}))
  if(scenario==='shared'){
    checks.unshift({id:'Sheet',p:.65,cost:2})
    for(const s of sites)s.ids.unshift('Sheet')
  }else if(scenario==='mixed'){
    for(const c of checks){
      if(c.id==='F6'){c.p=.35;c.cost=3}
      if(c.id==='H14'){c.p=.55;c.cost=2}
    }
  }else if(scenario!=='equal')throw Error('Unknown scenario')
  return decisionGraph(sites,checks)
}
if(typeof module!=='undefined')module.exports={decisionGraph,reviewCase}
