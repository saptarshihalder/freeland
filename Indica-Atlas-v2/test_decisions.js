const assert=require('node:assert/strict')
const {decisionGraph,reviewCase}=require('./decisions')
const engine=require('./planner')(require('./data/falta.json'))
const close=(a,b)=>assert(Math.abs(a-b)<1e-8,a+' differs from '+b)
const index=b=>31-Math.clz32(b)
function* permutations(a) {
  if(!a.length){yield [];return}
  for(const i of a)for(const tail of permutations(a.filter(j=>j!==i)))yield [i,...tail]
}
let bruteTests=0
function independent(g){
  // Oracle using all completions of a partial assignment. Does not reduce clauses.
  const n=g.ids.length,top=g.all
  const truth=Array.from({length:top+1},(_,s)=>g.masks.some(m=>(s&m)===m))
  const relevant=new Map()
  function active(a,b){
    const key=a*(top+1)+b
    if(relevant.has(key))return relevant.get(key)
    let use=0
    for(let i=0;i<=top;i++)if((i&a)===a&&!(i&b)){
      for(let j=0;j<n;j++)if(!((a|b)&(1<<j))&&truth[i]!==truth[i^(1<<j)])use|=1<<j
    }
    relevant.set(key,use)
    return use
  }
  const worlds=truth.map((_,w)=>g.checks.reduce((p,c,i)=>p*((w&(1<<i))?c.p:1-c.p),1))
  function orderCost(order,skip){
    let ans=0
    for(let w=0;w<=top;w++){
      let a=0,b=0
      for(const j of order){
        const use=active(a,b)
        if(!use)break
        if(skip&&!(use&(1<<j)))continue
        ans+=worlds[w]*g.checks[j].cost
        if(w&(1<<j))a|=1<<j
        else b|=1<<j
      }
      assert(!active(a,b))
    }
    return ans
  }
  let fixed=Infinity,priority=Infinity
  for(const order of permutations(g.ids.map((_,i)=>i))){
    fixed=Math.min(fixed,orderCost(order,false))
    priority=Math.min(priority,orderCost(order,true))
  }
  const f=g.fixed(),p=g.priority()
  close(fixed,f.cost);close(priority,p.cost);close(priority,f.skip(p.order))
  for(const r of [0,.15,1]){
    const memo=new Map()
    function optimal(a,b){
      const key=a*(top+1)+b
      if(memo.has(key))return memo.get(key)
      const mask=active(a,b)
      if(!mask)return 0
      let value=Infinity
      for(let i=0;i<n;i++)if(mask&(1<<i)){
        const c=g.checks[i]
        const yes=optimal(a|(1<<i),b),no=optimal(a,b|(1<<i))
        value=Math.min(value,c.cost+Math.max(...[Math.max(0,c.p-r),Math.min(1,c.p+r)].map(z=>z*yes+(1-z)*no)))
      }
      memo.set(key,value)
      return value
    }
    const opt=g.solve(r)
    close(optimal(0,0),opt.cost)
    for(let a=0;a<=top;a++)for(let b=0;b<=top;b++)if(!(a&b)){
      close(optimal(a,b),opt.at(a,b).cost)
      assert.equal(g.proof(a,b).kind,active(a,b)?'open':truth[a]?'yes':'no')
    }
    bruteTests++
  }
}
let seed=7365
const rand=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/2**32}
for(const items of [['ab','bc','de'],['qab','qbc','qde'],['a','b','c'],['ab','bc','ac'],['abc'],['ab','acd','ace','bde'],['qra','qrb','qrc']]){
  for(let i=0;i<3;i++){
    const tests=[...new Set(items.join(''))].map(id=>({id,cost:1+Math.floor(rand()*3),p:Math.round(rand()*10)/10}))
    independent(decisionGraph(items.map(x=>({ids:[...x]})),tests))
  }
}
const stats={}
for(const preset of ['equal','mixed','shared']){
  const g=reviewCase(engine,preset),f=g.fixed(),priority=g.priority(),a=g.solve(),r=g.solve(.15)
  close(f.evaluate(f.order),f.cost);close(f.skip(priority.order),priority.cost)
  assert(a.cost<=priority.cost+1e-9&&priority.cost<=f.cost+1e-9)
  assert(a.cost<=r.nominal+1e-9&&r.nominal<=r.cost+1e-9)
  let avg=0,robust=0,success=0,pcost=0,fcost=0
  const hit=(w)=>g.masks.some(m=>(m&w)===m)
  for(let w=0;w<=g.all;w++){
    const p=g.checks.reduce((q,c,j)=>q*((w&(1<<j))?c.p:1-c.p),1)
    const best=a.run(w),uncertain=r.run(w),actual=hit(w)
    for(const res of [best,uncertain]){
      assert.equal(res.success,actual)
      const pass=w&res.queried,fail=(~w)&res.queried
      assert.equal(hit(pass),actual);assert.equal(hit(g.all&~fail),actual)
    }
    success+=actual?p:0;avg+=p*best.spent;robust+=p*uncertain.spent
    let pre=0
    for(const id of f.order){
      if(hit(w&pre)||!hit(w|(~pre&g.all)))break
      fcost+=p*g.checks[g.ids.indexOf(id)].cost
      pre|=g.bit(id)
    }
    // Independent priority traversal using the unmasked candidate terms.
    let pass=0,fail=0
    for(const id of priority.order){
      const b=g.bit(id)
      const relevant=g.masks.some(m=>(m&b)&&!(m&fail)&&!hit((m&~b)|pass))
      if(!relevant)continue
      pcost+=p*g.checks[g.ids.indexOf(id)].cost
      if(w&b)pass|=b
      else fail|=b
    }
    assert.equal(hit(pass),actual);assert.equal(hit(g.all&~fail),actual)
  }
  close(avg,a.cost);close(robust,r.nominal);close(success,f.success)
  close(pcost,priority.cost);close(fcost,f.cost)
  const next=a.at().next
  stats[preset]={worlds:g.all+1,states:a.states,adaptive:a.cost,fixed:f.cost,priority:priority.cost,alphabetic:f.evaluate(g.ids),robust:r.cost,nominalRobust:r.nominal,first:next,pass:a.at(g.bit(next),0).next||null,fail:a.at(0,g.bit(next)).next||null}
  console.log(preset,stats[preset])
}
console.log('Small exhaustive comparisons',bruteTests)
if(process.argv.includes('--save'))require('fs').writeFileSync('data/decisions.json',JSON.stringify(stats))
