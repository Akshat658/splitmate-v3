import test from 'node:test';import assert from 'node:assert/strict';import{equalSplit,balances,simplify,seedGroups,seedExpenses}from'./ledger.js';
test('rounding preserves exact paise',()=>assert.deepEqual(equalSplit(100,['a','b','c']),{a:34,b:33,c:33}));
test('balances conserve money and suggested payments clear them',()=>{for(const g of seedGroups){const b=balances(g,seedExpenses,[]);assert.equal(Object.values(b).reduce((a,b)=>a+b),0);const s=simplify(b).map(x=>({...x,group:g.id}));assert.ok(Object.values(balances(g,seedExpenses,s)).every(n=>n===0))}});
test('invalid expenses rejected',()=>assert.throws(()=>equalSplit(0,['a'])));

import {splitAmount} from './ledger.js';
test('percentage allocation preserves every paise',()=>{assert.deepEqual(splitAmount(10001,['a','b','c'],'percent',{a:33.33,b:33.33,c:33.34}),{a:3333,b:3333,c:3335})});
test('weighted shares and extras preserve total',()=>{assert.deepEqual(splitAmount(10000,['a','b'],'ratio',{a:1,b:3}),{a:2500,b:7500});assert.deepEqual(splitAmount(10001,['a','b'],'adjust',{a:20}),{a:6001,b:4000})});
test('reject incorrect exact and percentage totals',()=>{assert.throws(()=>splitAmount(1000,['a','b'],'exact',{a:5,b:2}));assert.throws(()=>splitAmount(1000,['a','b'],'percent',{a:60,b:30}))});
test('two payer contributions and equal owed shares are separate',()=>{
 const group={id:'g',members:[{id:'a'},{id:'b'}]};
 const expenses=[{group:'g',payer:'a',payments:{a:10000,b:20000},amount:30000,shares:{a:15000,b:15000}}];
 assert.deepEqual(balances(group,expenses,[]),{a:-5000,b:5000});
 assert.deepEqual(simplify(balances(group,expenses,[])),[{from:'a',to:'b',amount:5000}]);
 assert.deepEqual(balances(group,expenses,[{group:'g',from:'a',to:'b',amount:5000}]),{a:0,b:0});
});
import {suggestedTransfers} from './ledger.js';
test('debt mode preserves direct counterparties or simplifies across people',()=>{
const g={id:'g',simplify:false,members:['a','b','c'].map(id=>({id}))};
const e=[{group:'g',payer:'b',amount:100,shares:{a:100}},{group:'g',payer:'c',amount:100,shares:{b:100}}];
assert.deepEqual(suggestedTransfers(g,e,[]),[{from:'a',to:'b',amount:100},{from:'b',to:'c',amount:100}]);
assert.deepEqual(suggestedTransfers({...g,simplify:true},e,[]),[{from:'a',to:'c',amount:100}]);
assert.deepEqual(suggestedTransfers(g,e,[{group:'g',from:'a',to:'b',amount:100}]),[{from:'b',to:'c',amount:100}]);
});
