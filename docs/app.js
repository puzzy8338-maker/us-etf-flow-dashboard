'use strict';
const $=id=>document.getElementById(id), C=ETFCompare, fmt=new Intl.NumberFormat('en-US',{maximumFractionDigits:4}), active=new Set('DRAM LYTE BAI JTEK IDEF MAGS CHAT NASA IETC VOLT DISK LAZR'.split(' '));
let dates=[],sheets={},tab=0,sortKey='',sortDir=-1,busy=false,availability={},displayLatest=false,latestIndex=null;
const tabs=['ETF股數變化','槓桿ETF','持股變化摘要','持股變化明細','新增持股','移除持股','股數增加Top','股數減少Top','權重變化Top'];
const labels={aum_source_today:'最新 AUM 來源',aum_source_compare:'比較日 AUM 來源',latest_status:'最新資料狀態',comparison_status:'比較狀態',snapshot_asof_today:'最新持股資料日期',snapshot_asof_compare:'比較日持股資料日期',etf:'ETF',issuer_today:'發行商',meta_asof_compare:'比較日歸檔日期',meta_asof_today:'今日歸檔日期',source_meta_asof_compare:'比較日來源日期',source_meta_asof_today:'今日來源日期',asof_adjustment_compare:'比較日補齊原因',asof_adjustment_today:'今日補齊原因',holding_asof_compare:'比較日持股歸檔日期',holding_asof_today:'今日持股歸檔日期',source_holding_asof_compare:'比較日持股來源日期',source_holding_asof_today:'今日持股來源日期',source_page_asof_compare:'比較日官網日期',source_page_asof_today:'今日官網日期',fund_name_today:'基金名稱',reference_security_today:'標的',target_today:'槓桿倍數',shares_outstanding_compare:'比較日流通股數',shares_outstanding_today:'今日流通股數',delta_shares_outstanding:'流通股數變化',delta_shares_outstanding_pct:'流通股數變化 (%)',nav_compare:'比較日 NAV',nav_today:'今日 NAV',delta_nav_pct:'NAV 變化 (%)',aum_usd_compare:'比較日 AUM (USD)',aum_usd_today:'今日 AUM (USD)',delta_aum_usd:'AUM 變化 (USD)',delta_aum_usd_pct:'AUM 變化 (%)',ticker:'持股代號',name:'持股名稱',change_status:'變動狀態',shares_held_compare:'比較日持股數',shares_held_today:'今日持股數',delta_shares_held:'持股數變化',delta_shares_held_pct:'持股數變化 (%)',weight_pct_compare:'比較日權重 (%)',weight_pct_today:'今日權重 (%)',delta_weight_pct:'權重變化 (pp)',market_value_usd_compare:'比較日市值 (USD)',market_value_usd_today:'今日市值 (USD)',delta_market_value_usd:'市值變化 (USD)',closing_price_today:'今日收盤價','Premium/Discount':'折溢價 (%)'};
const mainCols=['etf','meta_asof_today','latest_status','comparison_status','meta_asof_compare','source_meta_asof_compare','source_meta_asof_today','fund_name_today','shares_outstanding_compare','shares_outstanding_today','delta_shares_outstanding','delta_shares_outstanding_pct','nav_today','delta_nav_pct','aum_usd_today','delta_aum_usd','delta_aum_usd_pct'];
const levCols=['etf','issuer_today','reference_security_today','target_today','meta_asof_today','latest_status','comparison_status','meta_asof_compare','source_meta_asof_compare','source_meta_asof_today','shares_outstanding_compare','shares_outstanding_today','delta_shares_outstanding','delta_shares_outstanding_pct','nav_today','closing_price_today','Premium/Discount','aum_usd_today','delta_aum_usd_pct'];
const holdCols=['etf','latest_status','comparison_status','holding_asof_today','holding_asof_compare','change_status','ticker','name','shares_held_compare','shares_held_today','delta_shares_held','delta_shares_held_pct','weight_pct_compare','weight_pct_today','delta_weight_pct','market_value_usd_today','delta_market_value_usd','snapshot_asof_today','snapshot_asof_compare'];
function el(tag,txt,cls){let x=document.createElement(tag);if(txt!=null)x.textContent=txt;if(cls)x.className=cls;return x}
function dateLabel(d){return d.slice(0,4)+'-'+d.slice(4,6)+'-'+d.slice(6)}
function desc(d){const missing=['meta','holdings','leveraged'].filter(k=>!d[k]);return dateLabel(d.date)+(missing.length?' · 部分資料（缺 '+missing.join(' / ')+'）':'')+(d.strict===false?' ⚠ 日期未完全一致':'')}
async function getCSV(p){if(!p)return [];let r=await fetch('data/'+encodeURIComponent(p.file)+'?v='+encodeURIComponent(p.sha256||''),{cache:'no-cache'});if(!r.ok)throw Error('讀取 '+p.file+' 失敗');let s=await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text();return C.parseCSV(s)}
function download(blob,name){let x=document.createElement('a');x.href=URL.createObjectURL(blob);x.download=name;x.click();setTimeout(()=>URL.revokeObjectURL(x.href),10000)}
function showLinks(a,used){
  const d=$('rawLinks'),seen=new Set();d.replaceChildren();
  const add=(s,k,prefix)=>{if(!s[k]||seen.has(s[k].file))return;seen.add(s[k].file);let x=el('a',prefix+' '+k+' ('+s[k].rows.toLocaleString()+' rows)');x.href='data/'+encodeURIComponent(s[k].file);x.download=s[k].file;d.append(x)};
  for(const k of ['meta','holdings','leveraged'])add(a,k,a.synthetic?'最新資料（各ETF實際日期）':dateLabel(a.date));
  for(const {entry,kind} of used)add(entry,kind,'比較快照 '+dateLabel(entry.date));
}
async function latestManifest(){
  if(latestIndex)return latestIndex;
  const response=await fetch('data/latest.json',{cache:'no-store'});
  if(!response.ok)throw Error('最新資料尚未建置（latest.json '+response.status+'）');
  const m=await response.json();
  if(!m.synthetic||!m.date||!['meta','holdings','leveraged'].some(k=>m[k]?.file))throw Error('最新資料索引無效');
  if(!m.history||!['meta','holdings','leveraged'].every(k=>m.history[k]&&typeof m.history[k]==='object'))throw Error('比較日回溯索引尚未建置');
  return latestIndex=m;
}
function latestCoverage(a){
  const names={meta:'一般 ETF',holdings:'持股 ETF',leveraged:'槓桿 ETF'};
  return Object.keys(names).filter(k=>a[k]).map(k=>{
    const p=a[k],old=p.dates.at(-1);
    return names[k]+' '+p.etfs+' 檔（'+p.latest_etfs+' 檔為 '+dateLabel(a.date)+'，'+p.fallback_etfs+' 檔取較早資料'+(p.fallback_etfs&&old?'，最早 '+dateLabel(old):'')+'）';
  }).join('；');
}
const kinds=['meta','holdings','leveraged'];
const kindNames={meta:'一般 ETF',holdings:'持股 ETF',leveraged:'槓桿 ETF'};
async function loadComparison(current,manifest,selected,kind){
  const plan=C.comparisonPlan(current,manifest.history[kind],selected,kind);
  const tasks=[...plan],used=[],exact=[],rows=[];
  // Fetch only dated files actually needed by displayed ETFs, in bounded batches.
  for(let i=0;i<tasks.length;i+=4){
    const batch=await Promise.all(tasks.slice(i,i+4).map(async ([day,groups])=>{
      const entry=dates.find(d=>d.date===day);
      if(!entry?.[kind])throw Error('比較日索引與歷史檔不一致：'+day+' '+kind);
      const data=await getCSV(entry[kind]),checked=C.verifiedRows(data,day,kind);
      const matched=checked.rows.filter(r=>groups.has(C.groupId(r,kind)));
      const found=new Set(matched.map(r=>C.groupId(r,kind)));
      if([...groups].some(id=>!found.has(id)))throw Error('比較日索引與 ETF 日期不一致：'+day+' '+kind);
      return {entry,kind,date:day,rows:matched,excluded:[],synthetic:false,comparison:true};
    }));
    for(const x of batch){used.push({entry:x.entry,kind});exact.push(x);rows.push(...x.rows)}
  }
  const counts=new Map(),col=kind==='holdings'?'holding_asof':'meta_asof';
  for(const r of rows)counts.set(C.groupId(r,kind),r[col]);
  const total=new Set(current.map(r=>C.groupId(r,kind))).size;
  const fallback=tasks.reduce((n,[day,groups])=>n+(day<selected?groups.size:0),0);
  return {rows,used,exact,coverage:kindNames[kind]+' '+(counts.size-fallback)+' 檔為所選比較日、'+fallback+' 檔往前取資料、'+(total-counts.size)+' 檔無歷史比較資料'};
}
async function run(){
  if(busy)return;
  const isLatest=$('today').value==='latest';
  let a=isLatest?null:dates.find(d=>d.date===$('today').value),b=dates.find(d=>d.date===$('older').value);
  if((!isLatest&&!a)||!b)return;
  if(!isLatest&&a.date<=b.date){$('dateStatus').textContent='請選擇較新的今日日期與較舊的比較日期。';return}
  busy=true;$('compare').disabled=true;$('today').disabled=true;$('older').disabled=true;$('excel').disabled=true;$('csv').disabled=true;
  $('dateStatus').textContent='正在載入快照、逐檔回溯比較日及計算差異…';
  try{
    const manifest=await latestManifest();
    if(isLatest)a=manifest;
    if(isLatest&&a.date<b.date)throw Error('比較日晚於最近已收盤快照 '+dateLabel(a.date));
    const current=await Promise.all(kinds.map(async k=>{
      const rows=await getCSV(a[k]);
      return {date:a.date,kind:k,synthetic:isLatest,...(isLatest?C.verifiedLatestRows(rows,a.date,k):C.verifiedRows(rows,a.date,k))};
    }));
    const [am,ah,al]=current.map(x=>x.rows);
    const baselines=await Promise.all(kinds.map((k,i)=>loadComparison(current[i].rows,manifest,b.date,k)));
    const [bm,bh,bl]=baselines.map(x=>x.rows);
    const exact=[...current,...baselines.flatMap(x=>x.exact)];
    const hasMeta=!!am.length,hasHoldings=!!ah.length,hasLeveraged=!!al.length;
    availability={meta:hasMeta,holdings:hasHoldings,leveraged:hasLeveraged};displayLatest=isLatest;

    const mm=hasMeta?C.compareLatestMeta(am,bm,a.date,b.date):[],
          ll=hasLeveraged?C.compareLatestMeta(al,bl,a.date,b.date,true):[],
          detail=hasHoldings?C.compareLatestHoldings(ah,bh,a.date,b.date):[],
          sum=C.latestSummary(detail);
    sheets={'ETF股數變化':mm,'槓桿ETF':ll,'持股變化摘要':sum,'持股變化明細':detail,
      '新增持股':detail.filter(r=>r.change_status==='新增持股'),'移除持股':detail.filter(r=>r.change_status==='移除持股'),
      '股數增加Top':C.top(detail,'delta_shares_held'),'股數減少Top':C.top(detail,'delta_shares_held',true),
      '權重變化Top':C.top(detail,'abs_delta_weight_pct'),'today_meta_raw':am,'compare_meta_raw':bm};
    let warns=[];
    for(const x of exact){
      const prefix=x.synthetic?'最新資料':(x.comparison?'比較快照 ':'')+dateLabel(x.date);
      let mapped=[...new Set(x.rows.filter(r=>r.asof_adjustment).map(r=>r.etf))];
      if(mapped.length)warns.push(prefix+' '+x.kind+' 上一交易日／日期補齊：'+mapped.join(', ')+'（原始來源日期保留）');
      if(x.excluded.length)warns.push(prefix+' '+x.kind+' 日期不符／無日期，已排除：'+x.excluded.join(', '));
    }
    if(isLatest)for(const [k,label] of [['meta','一般 ETF'],['holdings','持股']]){
      if(a[k]?.missing_tracked?.length)warns.push(label+' 尚無已驗證有效快照：'+a[k].missing_tracked.join(', '));
    }
    if(manifest.skipped_files?.length)warns.push('回溯索引建置時排除 '+manifest.skipped_files.length+' 個無效歷史檔。');
    $('dateStatus').textContent=(isLatest?'最新資料（混合日期）：'+latestCoverage(a)+'。':'今日快照 '+dateLabel(a.date)+'（僅取該日已驗證資料）。')+
      ' 比較日 '+dateLabel(b.date)+'：'+baselines.map(x=>x.coverage).join('；')+'。各 ETF 分別取所選比較日當天或之前最近有效整組資料；實際日期相同、比較日較新或無歷史資料時不計變化。'+(warns.length?' ⚠ '+warns.join('；'):'');
    $('dateStatus').style.color=warns.length?'#a56b15':'#168258';
    showLinks(a,baselines.flatMap(x=>x.used));
    $('metrics').replaceChildren(...[['一般 ETF',hasMeta?mm.length:'暫無'],['槓桿 ETF',hasLeveraged?ll.length:'暫無'],['持股變化明細',hasHoldings?detail.length:'暫無'],['股數增加 / 減少',hasHoldings?detail.filter(r=>r.change_status==='股數增加').length.toLocaleString()+' / '+detail.filter(r=>r.change_status==='股數減少').length.toLocaleString():'暫無']].map(([s,n])=>{let d=el('div',null,'metric');d.append(el('span',s),el('strong',typeof n==='number'?n.toLocaleString():n));return d}));
    tab=hasMeta?0:hasLeveraged?1:2;setTab(tab);$('excel').disabled=false;$('csv').disabled=false;
  }catch(e){$('dateStatus').textContent='比較失敗：'+e.message;sheets={};$('metrics').replaceChildren();render()}
  finally{busy=false;$('compare').disabled=false;$('today').disabled=false;$('older').disabled=false}
}
function setTab(i){tab=i;sortKey=i===0||i===1?'delta_shares_outstanding_pct':'';sortDir=-1;$('search').value='';let rs=sheets[tabs[i]]||[];$('etfFilter').replaceChildren(new Option('全部 ETF',''),...[...new Set(rs.map(r=>r.etf).filter(Boolean))].sort().map(x=>new Option(x,x)));[...$('tabs').children].forEach((x,j)=>x.classList.toggle('active',i===j));$('tabTitle').textContent=tabs[i];$('tabDesc').textContent=i===0?'一般 ETF 流通股數、NAV、AUM 比較；≈ 表示 AUM 以官方 NAV × 股數估算':i===1?'發行商分類與最新折溢價，含 TradR、Direxion、Roundhill、REX/T-REX、GraniteShares':i===2?'依 ETF 彙整持股數量、權重和市值':'依持股代號比較股數、權重與市值';$('notice').textContent=availability[i===0?'meta':i===1?'leveraged':'holdings']===false?'此類型尚無已驗證今日快照。':'比較日缺資料時逐檔往前尋找。實際日期可能不同；只對有較新快照且存在有效歷史資料的 ETF 計算變化。';render()}
function filtered(){let rs=sheets[tabs[tab]]||[],q=$('search').value.trim().toLowerCase(),e=$('etfFilter').value;let out=rs.filter(r=>(!e||r.etf===e)&&(!q||Object.values(r).some(v=>String(v??'').toLowerCase().includes(q))));if(sortKey)out.sort((a,b)=>{let x=a[sortKey],y=b[sortKey];if(x==null||x==='')return y==null||y===''?0:1;if(y==null||y==='')return -1;return sortDir*(typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y)))});return out}
function render(){
  let rows=filtered(),keys=[...new Set((sheets[tabs[tab]]||[]).slice(0,100).flatMap(Object.keys))],preferred=tab===0?mainCols:tab===1?levCols:tab===2?['etf','latest_status','comparison_status',...keys]:holdCols;
  let cols=C.orderedColumns(keys,preferred),h=el('tr');
  for(let k of cols){let title=labels[k]||k;if(displayLatest)title=title.replace(/^今日/,'最新');let th=el('th',title+(sortKey===k?(sortDir===1?' ↑':' ↓'):''));th.title=k;th.onclick=()=>{sortDir=sortKey===k?-sortDir:-1;sortKey=k;render()};h.append(th)}
  $('thead').replaceChildren(h);
  const fragment=document.createDocumentFragment();
  for(const r of rows){let tr=el('tr',null,active.has(r.etf)?'active-etf':'');for(let k of cols){let v=r[k],td=el('td',v==null||v===''?'—':typeof v==='number'?fmt.format(v):v,typeof v==='number'?'num':'');if(typeof v==='number'&&/delta|變化/.test(k)&&v!==0)td.classList.add(v>0?'positive':'negative');td.title=String(v??'');if(k.startsWith('aum_source_')){if(v==='ishares_nav_x_shares_estimate')td.textContent='NAV × 股數（估算）';if(v==='ishares_key_fund_facts')td.textContent='iShares 官網';}if(typeof v==='number'&&((k==='aum_usd_today'&&r.aum_source_today==='ishares_nav_x_shares_estimate')||(k==='aum_usd_compare'&&r.aum_source_compare==='ishares_nav_x_shares_estimate')||(/^delta_aum_usd/.test(k)&&(r.aum_source_today==='ishares_nav_x_shares_estimate'||r.aum_source_compare==='ishares_nav_x_shares_estimate')))){td.textContent='≈'+fmt.format(v);td.title='由官方 NAV × 流通股數估算（非官方公布 AUM）';}tr.append(td)}fragment.append(tr)}
  if(!rows.length){let tr=el('tr'),td=el('td','無符合條件的資料');td.colSpan=Math.max(cols.length,1);tr.append(td);fragment.append(tr)}
  $('tbody').replaceChildren(fragment);
  $('rowCount').textContent=rows.length.toLocaleString()+' 筆';
  const wrap=document.querySelector('.tableWrap');if(wrap)wrap.scrollTop=0;
}
$('tabs').replaceChildren(...tabs.map((x,i)=>{let btn=el('button',x,i===0?'active':'');btn.onclick=()=>setTab(i);return btn}));$('compare').onclick=run;$('search').oninput=render;$('etfFilter').onchange=render;$('excel').onclick=()=>{try{download(ETFWorkbook(sheets),'ETF_compare_'+$('today').value+'_vs_'+$('older').value+'.xlsx')}catch(e){$('dateStatus').textContent='Excel 匯出失敗：'+e.message}};$('csv').onclick=()=>{let rs=filtered(),keys=C.orderedColumns([...new Set(rs.flatMap(Object.keys))],[]);let esc=x=>{let s=String(x??'');if(typeof x!=='number'&&/^[=+\-@]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'};download(new Blob(['\ufeff'+[keys.map(esc).join(','),...rs.map(r=>keys.map(k=>esc(r[k])).join(','))].join('\r\n')],{type:'text/csv;charset=utf-8'}),tabs[tab]+'_'+$('today').value+'_vs_'+$('older').value+'.csv')};
(async()=>{try{let r=await fetch('data/index.json',{cache:'no-store'});if(!r.ok)throw Error('index.json '+r.status);let idx=await r.json();dates=idx.dates;$('archiveInfo').textContent=idx.dates.length+' 個日期 · '+dates.filter(d=>d.paired).length+' 組配對 · '+(dates.at(-1)?dateLabel(dates.at(-1).date):'—')+' ～ '+(dates[0]?dateLabel(dates[0].date):'—');$('today').replaceChildren(new Option('最新資料','latest'),...dates.map(d=>new Option(desc(d),d.date)));$('older').replaceChildren(...dates.map(d=>new Option(desc(d),d.date)));if(dates.length){const manifest=await latestManifest(),b=C.defaultBaseline(dates,manifest);$('today').value='latest';if(!b)throw Error('沒有有效比較日');$('older').value=b.date;await run()}else $('dateStatus').textContent='尚無日期快照。';try{let r=await fetch('data/last-run.json',{cache:'no-store'});if(r.ok){let run=await r.json();$('runStatus').textContent=JSON.stringify(run,null,2);if(run.completed_at_taipei){$('latestRun').textContent='最近擷取完成（台灣時間）：'+run.completed_at_taipei.replace('T',' ').replace('+08:00','')+(run.status==='partial'?' · 有未完整資料，詳見更新資訊':'')}}}catch{} }catch(e){$('dateStatus').textContent='資料索引載入失敗：'+e.message}})();
