const assert=require('node:assert/strict');
require('../docs/compare.js');const C=global.ETFCompare;
const d3='20261229',d2='20261228',d1='20261224';
const m=(etf,d,shares,extra={})=>({etf,meta_asof:d,shares_outstanding:String(shares),...extra});
const current=[m('A',d3,120),m('B',d2,95),m('C',d1,80),m('D',d3,77)];
const base=[m('A',d2,100),m('B',d2,95)];
const good=C.verifiedLatestRows([...current,m('X','20261230',1),m('Y',d3,2),m('Y',d2,2)],d3,'meta');
assert.deepEqual(good.excluded,['X','Y']);
const rows=C.compareLatestMeta(good.rows,base,d3,d2);
const by=Object.fromEntries(rows.map(r=>[r.etf,r]));
assert.equal(by.A.delta_shares_outstanding_pct,20);
assert.equal(by.B.meta_asof_today,d2);
assert.equal(by.B.shares_outstanding_today,95);
assert.equal(by.B.delta_shares_outstanding_pct,null);
assert.equal(by.B.comparison_status,'同日資料，暫不計變化');
assert.equal(by.C.latest_status,'沿用較早資料');
assert.equal(by.C.delta_shares_outstanding_pct,null);
assert.equal(by.D.comparison_status,'缺比較日資料');
assert.equal(rows[0].etf,'A');
const lev=C.compareLatestMeta(current.map(r=>({...r,issuer:'I'})),base.map(r=>({...r,issuer:'I'})),d3,d2,true);
assert.equal(lev[0].delta_shares_outstanding_pct,20);
const h=(etf,d,ticker,shares)=>({etf,holding_asof:d,ticker,shares_held:String(shares),weight_pct:'10',market_value_usd:'100'});
const detail=C.compareLatestHoldings(
  [h('A',d3,'X',12),h('A',d3,'NEW',5),h('B',d2,'Y',7),h('C',d1,'Z',3)],
  [h('A',d2,'X',10),h('A',d2,'OLD',10),h('B',d2,'Y',7)],d3,d2);
assert.equal(detail.find(r=>r.ticker==='NEW').change_status,'新增持股');
assert.equal(detail.find(r=>r.ticker==='OLD').change_status,'移除持股');
const b=detail.find(r=>r.etf==='B'),c=detail.find(r=>r.etf==='C');
assert.equal(b.snapshot_asof_today,d2);
assert.equal(b.delta_shares_held,null);
assert.equal(b.change_status,'同日資料，暫不計變化');
assert.equal(c.shares_held_today,3);
assert.equal(c.change_status,'缺比較日資料');
assert(!detail.some(r=>r.etf==='C'&&r.change_status==='新增持股'));
assert.equal(C.top(detail,'delta_shares_held').length,1);
const summary=C.latestSummary(detail);
assert.equal(summary.find(r=>r.etf==='B')['總市值變化(USD)'],null);
assert.equal(summary.find(r=>r.etf==='C')['持股數_compare'],null);
assert.equal(summary.find(r=>r.etf==='C')['持股數_today'],1);
assert.equal(summary.find(r=>r.etf==='A')['新增持股數'],1);
console.log('Latest view: per-ETF actual dates, fallback, same-day/missing comparisons and holdings guards passed');

// Comparison-day fallback uses the newest verified whole group no later than
// the requested day, never materializes a date or falls forward.
const history={A:[d3,d2,d1],B:[d3,d1],C:[d1],D:[d3],E:[d3]};
const plan=C.comparisonPlan(current,history,d2,'meta');
assert.deepEqual([...plan].map(([d,k])=>[d,[...k]]),[[d2,['A']],[d1,['B','C']]]);
const fallbackBase=[m('A',d2,100),m('B',d1,80),m('C',d1,80)];
const fallbackRows=C.compareLatestMeta(current,fallbackBase,d3,d2);
const f=Object.fromEntries(fallbackRows.map(r=>[r.etf,r]));
assert.equal(f.B.meta_asof_compare,d1);
assert.equal(f.B.delta_shares_outstanding,15);
assert.equal(f.B.comparison_status,'可比較（比較日往前補齊）');
assert.equal(f.C.comparison_status,'同日資料，暫不計變化');
assert.equal(f.C.delta_shares_outstanding,null);
assert.equal(f.D.comparison_status,'缺比較日資料');
assert.equal(C.compareLatestMeta([m('A',d3,120)],[m('A',d3,100)],d3,d2)[0].delta_shares_outstanding,null);
const lp=C.comparisonPlan([{etf:'LEV',issuer:'I'},{etf:'LEV',issuer:'J'}],{'I\0LEV':[d2],'J\0LEV':[d3,d1]},d2,'leveraged');
assert.deepEqual([...lp].map(([d,k])=>[d,[...k]]),[[d2,['I\0LEV']],[d1,['J\0LEV']]]);
const holdFallback=C.compareLatestHoldings(
 [h('A',d3,'X',12),h('A',d3,'NEW',5)],
 [h('A',d1,'X',10),h('A',d1,'OLD',10)],d3,d2);
assert.equal(holdFallback.find(r=>r.ticker==='X').delta_shares_held,2);
assert.equal(holdFallback.find(r=>r.ticker==='OLD').change_status,'移除持股');
assert.equal(holdFallback.find(r=>r.ticker==='NEW').change_status,'新增持股');
assert(holdFallback.every(r=>r.snapshot_asof_compare===d1));
assert.equal(C.latestSummary(holdFallback)[0]['新增持股數'],1);
assert.deepEqual(C.defaultBaseline([{date:d3},{date:d2},{date:d1}],{date:d3,history:{meta:{A:[d3,d1]},holdings:{},leveraged:{}}}),{date:d1});
const audit=['latest_status','comparison_status','source_meta_asof_today','source_meta_asof_compare'];
assert.deepEqual(C.orderedColumns(['etf',...audit,'shares_outstanding_today','other'],['etf',...audit]),['etf','shares_outstanding_today','other',...audit]);
assert.equal(C.verifiedRows([m('A','December 24, 2026',100)],d1,'meta').rows.length,1);
assert.equal(C.verifiedRows([m('A','12/24/2026',100)],d1,'meta').rows.length,1);
console.log('Comparison fallback: earlier verified group, no lookahead, issuer isolation, statuses, default baseline and audit column order passed');

// All seven holdings tabs: keep both actual holdings dates as the final two
// columns, even when optional source / audit columns arrive after them.
const holdingDates=['snapshot_asof_today','snapshot_asof_compare'];
const bothDirections=C.compareLatestHoldings(
  [{...h('A',d3,'UP',12),weight_pct:'12'},h('A',d3,'DOWN',5),h('A',d3,'NEW',5)],
  [h('A',d1,'UP',10),h('A',d1,'DOWN',7),h('A',d1,'OLD',10)],d3,d2);
const holdingTabs={
  '持股變化摘要':C.latestSummary(bothDirections),
  '持股變化明細':bothDirections,
  '新增持股':bothDirections.filter(r=>r.change_status==='新增持股'),
  '移除持股':bothDirections.filter(r=>r.change_status==='移除持股'),
  '股數增加Top':C.top(bothDirections,'delta_shares_held'),
  '股數減少Top':C.top(bothDirections,'delta_shares_held',true),
  '權重變化Top':C.top(bothDirections,'abs_delta_weight_pct')
};
for(const [tab,rs] of Object.entries(holdingTabs)){
  assert(rs.length>0,tab);
  // Deliberately append an extra column to detect dynamic columns escaping
  // to the right of the date pair, and simulate both table and CSV order.
  for(const r of rs){assert.equal(r.snapshot_asof_today,d3);assert.equal(r.snapshot_asof_compare,d1);r.extra_audit='test';}
  const keys=[...new Set(rs.flatMap(Object.keys))];
  for(const preferred of [[],['etf',...holdingDates,'latest_status','comparison_status',...keys]]){
    const actual=C.orderedColumns(keys,preferred);
    assert.deepEqual(actual.slice(-2),holdingDates,tab);
    assert.equal(actual.length,keys.length,tab);
    assert.deepEqual(new Set(actual),new Set(keys),tab);
    assert.equal(actual[0],'etf',tab);
  }
}
assert.deepEqual(C.orderedColumns(['etf','latest_status','nav_today'],['etf']),['etf','nav_today','latest_status']);
assert.deepEqual(C.orderedColumns(['etf','snapshot_asof_compare','extra'],['etf']),['etf','extra','snapshot_asof_compare']);
require('../docs/xlsx.js');
(async()=>{
  const file=global.ETFWorkbook(holdingTabs);
  // The XLSX writer uses uncompressed ZIP entries, so inspect the actual
  // header XML of each generated sheet without a third-party ZIP library.
  const xml=new TextDecoder().decode(await file.arrayBuffer());
  const headerRows=[...xml.matchAll(/<row r="1">(.*?)<\/row>/gs)];
  assert.equal(headerRows.length,7);
  for(const [,header] of headerRows){
    const fields=[...header.matchAll(/<t xml:space="preserve">(.*?)<\/t>/gs)].map(x=>x[1]);
    assert.deepEqual(fields.slice(-2),holdingDates);
    assert(fields.includes('extra_audit'));
  }
  console.log('All seven holdings tabs and CSV/XLSX date columns end in latest / comparison holdings date; field values unchanged.');
})().catch(e=>{console.error(e);process.exitCode=1});

// Tema's old undated XLSX parser lost the Identifier field; the new dated
// CSV restores it. Match old/new security identities without treating the
// whole portfolio as added/removed, and do not merge two share classes.
const temOld=[
 {etf:'DISK',holding_asof:d2,ticker:'',cusip:'',name:'SK HYNIX INC',shares_held:100,weight_pct:15},
 {etf:'DISK',holding_asof:d2,ticker:'',cusip:'78392B206',name:'SK HYNIX INC',shares_held:10,weight_pct:1},
 {etf:'DISK',holding_asof:d2,ticker:'',cusip:'595112103',name:'MICRON TECHNOLOGY INC',shares_held:20,weight_pct:15}
];
const temNew=[
 {etf:'DISK',holding_asof:d3,ticker:'000660 KS',cusip:'',name:'SK HYNIX INC',shares_held:120,weight_pct:17},
 {etf:'DISK',holding_asof:d3,ticker:'SKHY',cusip:'78392B206',name:'SK HYNIX INC',shares_held:12,weight_pct:1},
 {etf:'DISK',holding_asof:d3,ticker:'MU',cusip:'595112103',name:'MICRON TECHNOLOGY INC',shares_held:20,weight_pct:15}
];
const tem=C.compareLatestHoldings(temNew,temOld,d3,d2);
assert.equal(tem.length,3);
assert(tem.every(r=>r.exists_today===1&&r.exists_compare===1));
assert.equal(tem.find(r=>r.ticker==='000660 KS').delta_shares_held,20);
assert.equal(tem.find(r=>r.ticker==='SKHY').delta_shares_held,2);
assert.equal(tem.find(r=>r.ticker==='MU').delta_shares_held,0);
console.log('Tema new ticker vs old missing ticker: no false additions or removals; separate share classes preserved.');

// iShares global funds may contain matching local tickers on different markets.
// Keep securities separate using ISIN and bridge a uniquely identified legacy row.
const ixToday=[{etf:'IXN',ticker:'1234',name:'A',isin:'JP0000000001',shares_held:'10',weight_pct:'50',market_value_usd:'100'},
               {etf:'IXN',ticker:'1234',name:'B',isin:'HK0000000002',shares_held:'20',weight_pct:'50',market_value_usd:'200'}];
const ixOld=ixToday.map(r=>({...r,shares_held:'5'}));
assert.equal(C.compareHoldings(ixToday,ixOld).length,2);
assert.equal(C.compareHoldings([{etf:'IYW',ticker:'AAPL',isin:'US0378331005',shares_held:'20'}],[{etf:'IYW',ticker:'AAPL',shares_held:'10'}]).length,1);
