const fs=require('node:fs'),zlib=require('node:zlib'),assert=require('node:assert/strict');require('../docs/compare.js');require('../docs/xlsx.js');const C=global.ETFCompare;
const idx=JSON.parse(fs.readFileSync('docs/data/index.json'));const a=idx.dates.find(x=>x.date==='20261223'),b=idx.dates.find(x=>x.date==='20261222');
function read(x,k){return C.parseCSV(zlib.gunzipSync(fs.readFileSync('docs/data/'+x[k].file)).toString())}
assert.equal(C.parseCSV('a,b\n"hello,world","a""b"\r\n')[0].b,'a"b');
let m=C.compareMeta(read(a,'meta'),read(b,'meta')),l=C.compareMeta(read(a,'leveraged'),read(b,'leveraged'),true),h=C.compareHoldings(read(a,'holdings'),read(b,'holdings')),s=C.summary(h);
assert.equal(m.find(x=>x.etf==='DIA').shares_outstanding_today,90390000);
assert.equal(l.find(x=>x.etf==='AAOX')['Premium/Discount'],-.06);
assert(h.length>4000);assert.equal(s.reduce((n,r)=>n+r['持股數_today'],0),h.reduce((n,r)=>n+r.exists_today,0));
assert.equal(C.compareMeta([{etf:'A',shares_outstanding:''}],[{etf:'A',shares_outstanding:1}])[0].delta_shares_outstanding,null);
assert.equal(C.compareHoldings([{etf:'X',ticker:'A',shares_held:3}],[{etf:'X',ticker:'B',shares_held:1}]).find(r=>r.ticker==='A').change_status,'新增持股');
console.log({meta:m.length,leveraged:l.length,detail:h.length,summary:s.length});
(async()=>fs.writeFileSync('/tmp/etf-test.xlsx',Buffer.from(await ETFWorkbook({'ETF股數變化':m,'槓桿ETF':l,'持股變化摘要':s,'持股變化明細':h}).arrayBuffer())))();
