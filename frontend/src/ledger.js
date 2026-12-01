export const currency = n => new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(Math.abs(n)/100);
export function equalSplit(amount, ids){if(!Number.isSafeInteger(amount)||amount<=0||!ids.length)throw Error('Enter a valid amount and participants');const q=Math.floor(amount/ids.length),r=amount%ids.length;return Object.fromEntries(ids.map((id,i)=>[id,q+(i<r?1:0)]))}
export function balances(group, expenses, settlements){const b=Object.fromEntries(group.members.map(m=>[m.id,0]));for(const e of expenses.filter(e=>e.group===group.id)){for(const [id,n] of Object.entries(e.payments||{[e.payer]:e.amount}))b[id]+=n;for(const [id,share] of Object.entries(e.shares))b[id]-=share}for(const s of settlements.filter(s=>s.group===group.id)){b[s.from]+=s.amount;b[s.to]-=s.amount}return b}
export function simplify(b){let debt=Object.entries(b).filter(x=>x[1]<0).map(([id,n])=>[id,-n]).sort((a,b)=>b[1]-a[1]);let credit=Object.entries(b).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]);const out=[];let i=0,j=0;while(i<debt.length&&j<credit.length){let amount=Math.min(debt[i][1],credit[j][1]);out.push({from:debt[i][0],to:credit[j][0],amount});debt[i][1]-=amount;credit[j][1]-=amount;if(!debt[i][1])i++;if(!credit[j][1])j++}return out}
export const me={id:'me',name:'Akshat',color:'#b9eb76'};
export const friends=[me,{id:'r',name:'Rohan',color:'#f7b98f'},{id:'a',name:'Aditya',color:'#a7baf9'},{id:'s',name:'Sam',color:'#deb2ef'},{id:'k',name:'Karan',color:'#f3d782'}];
export const seedGroups=[{id:'college',name:'College Gang',description:'Everyday expenses',emoji:'🎓',members:friends},{id:'trip',name:'Weekend getaway',description:'Trips & adventures',emoji:'🏔️',members:friends.slice(0,3)}];
const expense=(id,group,title,amount,payer,ids,category,date)=>({id,group,title,amount,payer,shares:equalSplit(amount,ids),category,date});
export const seedExpenses=[expense('e1','college','Lunch after class',125000,'me',friends.map(x=>x.id),'Food','2026-11-30'),expense('e2','college','Pickleball court',80000,'r',friends.map(x=>x.id),'Sports','2026-11-29'),expense('e3','trip','Fuel for the drive',60000,'a',['me','r','a'],'Transport','2026-11-28'),expense('e4','college','Coffee & snacks',45000,'me',['me','r','s'],'Food','2026-11-27')];

// Allocate integer paise, with largest-remainder rounding and stable tie order.
export function splitAmount(total, ids, mode='equal', values={}) {
  if (!Number.isSafeInteger(total)||total<=0||!ids.length||new Set(ids).size!==ids.length) throw Error('Enter a positive amount and select people');
  if(mode==='equal') return equalSplit(total,ids);
  const nums=ids.map(id=>Number(values[id]||0));
  if(nums.some(n=>!Number.isFinite(n)||n<0)) throw Error('Enter valid non-negative values');
  if(mode==='exact'||mode==='adjust'){
    const cents=nums.map(n=>Math.round(n*100));
    if(cents.some(n=>!Number.isSafeInteger(n))||cents.reduce((a,b)=>a+b,0)>total) throw Error('Amounts exceed the bill');
    const remaining=total-cents.reduce((a,b)=>a+b,0);
    if(mode==='exact'&&remaining!==0) throw Error('Amounts owed must equal the bill');
    const extra=remaining?equalSplit(remaining,ids):{};
    return Object.fromEntries(ids.map((id,i)=>[id,cents[i]+(extra[id]||0)]));
  }
  const sum=nums.reduce((a,b)=>a+b,0);
  if(!sum||(mode==='percent'&&Math.abs(sum-100)>1e-7)) throw Error(mode==='percent'?'Percentages must total 100%':'Enter at least one positive share');
  const raw=nums.map(n=>total*(n/sum)), cents=raw.map(Math.floor);
  let remainder=total-cents.reduce((a,b)=>a+b,0);
  const order=ids.map((_,i)=>i).sort((a,b)=>(raw[b]-cents[b])-(raw[a]-cents[a])||a-b);
  for(let i=0;i<remainder;i++) cents[order[i%order.length]]++;
  return Object.fromEntries(ids.map((id,i)=>[id,cents[i]]));
}

// Preserve expense-local counterparties if debt simplification is disabled.
export function suggestedTransfers(group,expenses,settlements) {
  if(group.simplify!==false)return simplify(balances(group,expenses,settlements));
  const pairs=new Map();
  const add=(from,to,amount)=>{if(from===to)return;const [a,b]=[from,to].sort();const key=JSON.stringify([a,b]);pairs.set(key,(pairs.get(key)||0)+(from===a?amount:-amount))};
  for(const e of expenses.filter(e=>e.group===group.id)){
    const b=Object.fromEntries(group.members.map(m=>[m.id,0]));
    for(const [id,n] of Object.entries(e.payments||{[e.payer]:e.amount}))b[id]+=n;
    for(const [id,n] of Object.entries(e.shares))b[id]-=n;
    for(const t of simplify(b))add(t.from,t.to,t.amount);
  }
  for(const s of settlements.filter(s=>s.group===group.id))add(s.to,s.from,s.amount);
  return [...pairs].filter(([,n])=>n).map(([key,n])=>{const [a,b]=JSON.parse(key);return {from:n>0?a:b,to:n>0?b:a,amount:Math.abs(n)}});
}
