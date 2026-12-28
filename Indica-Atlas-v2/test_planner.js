const assert=require('node:assert/strict'),planner=require('./planner'),d=require('./data/falta.json'),engine=planner(d)
let seed=97131
function rand(n){seed=(1664525*seed+1013904223)>>>0;return seed%n}
function subsets(a){
  return Array.from({length:1<<a.length},(_,i)=>a.filter((_,j)=>i&(1<<j)))
}
function exhaustive(d,target,k,mode,excluded){
  const ids=Object.keys(d.lots).filter(i=>!excluded.includes(i)),near={},group={}
  for(const [index,grid] of d.blocks.entries()){
    grid.forEach((row,r)=>row.forEach((id,c)=>{
      group[id]=index
      near[id]=[grid[r-1]?.[c],grid[r+1]?.[c],row[c-1],row[c+1]].filter(Boolean)
    }))
  }
  function hasSite(S){
    let left=new Set(S)
    while(left.size){
      let q=[left.values().next().value],cost=0
      while(q.length){
        let x=q.pop()
        if(left.delete(x)){cost+=d.lots[x][0];q.push(...near[x])}
      }
      if(cost>=target)return true
    }
    return false
  }
  const total=s=>s.reduce((a,i)=>a+d.lots[i][0],0)
  const which=x=>mode==='block'?group[x]:mode==='plot'?x:'all'
  for(const S of subsets(ids).sort((a,b)=>a.length-b.length||total(a)-total(b))){
    const failures=subsets([...new Set(S.map(which))]).filter(t=>t.length<=k)
    if(failures.every(T=>hasSite(S.filter(id=>!T.includes(which(id))))))return [S.length,total(S)]
  }
  return null
}
let count=0
for(let i=0;i<50;i++){
  const tiny={lots:{},partial:[],blocks:[[['a','b'],['c','d']],[['e','f','g']]]}
  for(let j of 'abcdefg')tiny.lots[j]=[100+rand(1100)]
  const target=400+rand(2000),ex=i%3===0?['abcdefg'[rand(7)]]:[]
  for(let k of [0,1,2])for(let mode of ['plot','block','source']){
    let {choice}=planner(tiny).plan(target,k,mode,ex)
    assert.deepEqual(choice?[choice.ids.length,choice.area]:null,exhaustive(tiny,target,k,mode,ex))
    count++
  }
}
const q=engine.plan(5000,1)
assert.equal(q.choice.ids.length,5)
assert.equal(q.maxCut,4)
assert.equal(q.choice.area,10360)
assert.equal(q.candidates.length,8)
assert.equal(engine.remove(q.sites,'plot',q.choice.witness).length,0)
assert.equal(engine.plan(5000,1,'source').choice,null)
for(const id of q.choice.ids)assert(engine.remove(q.sites,'plot',[id]).length>0)
let proofs=0
function* choose(ids,k,start=0,base=[]){
  if(!k){yield base;return}
  for(let i=start;i<=ids.length-k;i++)yield*choose(ids,k-1,i+1,[...base,ids[i]])
}
for(let target=2000;target<=12000;target+=250)for(const mode of ['plot','block','source'])for(let k=0;k<=3;k++){
  const r=engine.plan(target,k,mode)
  if(!r.choice){assert(r.maxCut<=k);continue}
  const losses=mode==='plot'?r.choice.ids:mode==='source'?['source']:[...new Set(r.sites.map(s=>s.index))]
  for(const test of choose(losses,k)){
    assert(engine.remove(r.sites,mode,test).length);proofs++
  }
  assert.equal(engine.remove(r.sites,mode,r.choice.witness).length,0)
}
console.log(count,'comparisons to independent exhaustive search and',proofs,'survival checks passed.')
