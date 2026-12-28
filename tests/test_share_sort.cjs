'use strict';
const assert=require('node:assert/strict');
require('../docs/compare.js');
const C=global.ETFCompare;
// Positive -> zero -> negative -> unavailable; not absolute magnitude.
const base=[
  {etf:'AAA',shares_outstanding:'100'}, {etf:'BBB',shares_outstanding:'100'},
  {etf:'CCC',shares_outstanding:'100'}, {etf:'DDD',shares_outstanding:'100'},
  {etf:'EEE',shares_outstanding:'0'}, {etf:'FFF',shares_outstanding:'100'},
  {etf:'GGG',shares_outstanding:'100'},
];
const today=[
  {etf:'AAA',shares_outstanding:'90'}, {etf:'BBB',shares_outstanding:'120'},
  {etf:'CCC',shares_outstanding:'100'}, {etf:'DDD',shares_outstanding:'105'},
  {etf:'EEE',shares_outstanding:'50'}, {etf:'GGG',shares_outstanding:''},
  {etf:'HHH',shares_outstanding:'300'},
];
const expected=['BBB','DDD','CCC','AAA','EEE','FFF','GGG','HHH'];
for (const leveraged of [false,true]){
  const withIssuer=rows=>rows.map(r=>({...r,issuer:'Test issuer'}));
  const result=C.compareMeta(withIssuer(today),withIssuer(base),leveraged);
  assert.deepEqual(result.map(r=>r.etf),expected);
  assert.deepEqual(result.map(r=>r.delta_shares_outstanding_pct),[20,5,0,-10,null,null,null,null]);
}
const real=(today,compare,lev)=>C.compareMeta(today,compare,lev);
const tied=real([{etf:'B',shares_outstanding:'200'},{etf:'A',shares_outstanding:'200'}],[{etf:'A',shares_outstanding:'100'},{etf:'B',shares_outstanding:'100'}],false);
assert.deepEqual(tied.map(r=>r.etf),['A','B']);
console.log('OK: both ETF tabs sorted by signed shares outstanding % descending; null values last; deterministic ties.');
