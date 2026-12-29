const assert=require('node:assert/strict');
require('../docs/compare.js');
const C=globalThis.ETFCompare;
const meta=[{etf:'XLK',meta_asof:'2026/12/23',shares_outstanding:'687610000'},
            {etf:'CIBR',meta_asof:'2026/12/24',shares_outstanding:'189200000'}];
const today=[{etf:'XLK',meta_asof:'2026/12/28',shares_outstanding:'688060000'},
             {etf:'CIBR',meta_asof:'2026/12/28',shares_outstanding:'189850000'}];
let old=C.verifiedRows(meta,'20261224','meta'),latest=C.verifiedRows(today,'20261228','meta');
assert.deepEqual(old.excluded,['XLK']);
let c=C.compareMeta(latest.rows,old.rows);
assert.equal(c.find(r=>r.etf==='XLK').delta_shares_outstanding,null);
assert.equal(c.find(r=>r.etf==='CIBR').delta_shares_outstanding,650000);
const hold=[{etf:'HACK',holding_asof:'2026/12/29',ticker:'AAA'},
            {etf:'XLK',holding_asof:'2026/12/28',ticker:'A'},
            {etf:'XLK',holding_asof:'',ticker:'B'}];
assert.deepEqual(C.verifiedRows(hold,'20261229','holdings').rows.map(r=>r.etf),['HACK']);
const dates=[{date:'20261229',holdings:{}},{date:'20261228',meta:{},holdings:{},leveraged:{}},{date:'20261224',meta:{},holdings:{},leveraged:{}}];
assert.deepEqual(C.defaultDates(dates).map(d=>d.date),['20261228','20261224']);
console.log('Strict date comparison and default-date checks passed');
