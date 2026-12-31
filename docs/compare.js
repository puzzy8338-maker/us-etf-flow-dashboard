/* Browser translation of v3.8.58 compare logic; no network dependency. */
(function(g){
const text=v=>String(v??'').replace(/\s+/g,' ').trim();
const num=v=>{let s=text(v).replace(/[$,%]/g,'');if(!s||/^(nan|none|<na>|n\/a|--|-|null)$/i.test(s))return null;const n=Number(s);return Number.isFinite(n)?n:null};
function parseCSV(s){s=s.replace(/^\uFEFF/,'');let rows=[],r=[],v='',q=false;for(let i=0;i<s.length;i++){const c=s[i];if(q){if(c==='"'){if(s[i+1]==='"'){v+='"';i++}else q=false}else v+=c}else if(c==='"')q=true;else if(c===','){r.push(v);v=''}else if(c==='\n'||c==='\r'){if(c==='\r'&&s[i+1]==='\n')i++;r.push(v);rows.push(r);r=[];v=''}else v+=c}if(v!==''||r.length){r.push(v);rows.push(r)}const h=rows.shift()||[];return rows.filter(a=>a.some(x=>x!=='')).map(a=>Object.fromEntries(h.map((x,i)=>[x,a[i]??''])))}
function union(a,b){return [...new Set([...a.keys(),...b.keys()])].sort()}
function deltas(row,a,b,cols){for(const c of cols){const x=num(a?.[c]),y=num(b?.[c]);row[c+'_compare']=y;row[c+'_today']=x;row['delta_'+c]=x===null||y===null?null:x-y;row['delta_'+c+'_pct']=x===null||y===null||y===0?null:(x-y)/y*100}return row}
function compareMeta(t,c,lev=false){const k=r=>lev?text(r.issuer)+'\0'+text(r.etf):text(r.etf);let A=new Map(t.map(r=>[k(r),r])),B=new Map(c.map(r=>[k(r),r]));let cols=['nav','shares_outstanding','aum_usd',lev?'closing_price':'net_cash_usd'];let out=union(A,B).map(k=>{const a=A.get(k),b=B.get(k);let r={etf:a?.etf??b?.etf};if(lev)r.issuer_today=a?.issuer??b?.issuer;r.meta_asof_compare=b?.meta_asof??'';r.meta_asof_today=a?.meta_asof??'';r.fund_name_today=a?.fund_name??'';if(lev){r.reference_security_today=a?.reference_security??'';r.target_today=a?.target??'';r['Premium/Discount']=num(a?.premium_discount_pct);r['Premium/Discount_USD']=num(a?.premium_discount_usd)}deltas(r,a,b,cols);for(const v of new Set([...Object.keys(a||{}),...Object.keys(b||{})]))if(!cols.includes(v)&&v!=='etf'&&v!=='issuer'){if(!(v+'_compare'in r))r[v+'_compare']=b?.[v]??'';if(!(v+'_today'in r))r[v+'_today']=a?.[v]??''}return r});return out.sort((a,b)=>{const x=a.delta_shares_outstanding_pct,y=b.delta_shares_outstanding_pct,xf=Number.isFinite(x),yf=Number.isFinite(y);return xf&&yf?y-x:xf?-1:yf?1:0})}
const holdingAuditFields=['holding_asof','source_holding_asof','source_page_asof','asof_adjustment'];
const holdingFields=['ticker','name','cusip','isin','sedol','sector','industry','asset_class','country','currency'],hc=['shares_held','weight_pct','market_value_usd'];
const temaEtfs=new Set(['DISK','LAZR','NASA','VOLT']);
const ishSector=r=>/^I[XY][A-Z]$/.test(text(r.etf).toUpperCase());
const identityValue=v=>{const x=text(v).toUpperCase();return ['','NAN','NONE','<NA>','—','--','-','N/A'].includes(x)?'':x};
const legacyHoldingKey=r=>['ticker','cusip','isin','sedol','name'].map(k=>text(r[k]).toUpperCase()).find(x=>x&&!['NAN','NONE','<NA>'].includes(x))||'UNKNOWN';
function holdingKeyFor(t,c){
  const names=new Map(), ids=new Map();
  const id=r=>identityValue(r.isin)||identityValue(r.cusip)||identityValue(r.sedol);
  const key=r=>text(r.etf).toUpperCase()+'\0'+identityValue(r.ticker);
  for(const r of [...t,...c]){
    if(ishSector(r)&&id(r)&&identityValue(r.ticker)){
      const k=key(r);if(!ids.has(k))ids.set(k,new Set());ids.get(k).add(id(r));
    }

    if(!temaEtfs.has(text(r.etf).toUpperCase())||identityValue(r.cusip))continue;
    const n=identityValue(r.name),ticker=identityValue(r.ticker);
    if(!n||!ticker)continue;
    const k=text(r.etf).toUpperCase()+'\0'+n;
    if(!names.has(k))names.set(k,new Set());
    names.get(k).add(ticker);
  }
  return r=>{
    if(ishSector(r)){
      if(id(r))return id(r);
      const matches=ids.get(key(r));
      if(matches?.size===1)return [...matches][0];
      if(matches?.size>1)return [identityValue(r.ticker),identityValue(r.country),identityValue(r.name)].join('|');
      return legacyHoldingKey(r);
    }
    if(!temaEtfs.has(text(r.etf).toUpperCase()))return legacyHoldingKey(r);
    const cusip=identityValue(r.cusip),ticker=identityValue(r.ticker),name=identityValue(r.name);
    if(cusip)return cusip;
    if(ticker)return ticker;
    const matches=names.get(text(r.etf).toUpperCase()+'\0'+name);
    return matches?.size===1?[...matches][0]:identityValue(r.isin)||identityValue(r.sedol)||name||'UNKNOWN';
  };
}
function aggregate(rs,holdingKey=legacyHoldingKey){let m=new Map();for(const r of rs){let hk=holdingKey(r);let k=text(r.etf)+'\0'+hk;if(!m.has(k))m.set(k,{etf:text(r.etf),holding_key:hk,...Object.fromEntries([...holdingFields,...holdingAuditFields].map(c=>[c,''])),...Object.fromEntries(hc.map(c=>[c,0]))});let a=m.get(k);for(const f of [...holdingFields,...holdingAuditFields]){if(!a[f])a[f]=text(r[f])}for(const c of hc)a[c]+=num(r[c])??0}return m}
function compareHoldings(t,c){const holdingKey=holdingKeyFor(t,c);let A=aggregate(t,holdingKey),B=aggregate(c,holdingKey);let out=union(A,B).map(k=>{let a=A.get(k),b=B.get(k);let r={etf:(a||b).etf,holding_key:(a||b).holding_key};for(const f of holdingFields)r[f]=a?.[f]||b?.[f]||'';for(const f of holdingAuditFields){r[f+'_compare']=b?.[f]||'';r[f+'_today']=a?.[f]||''}deltas(r,a,b,hc);r.exists_today=+!!a;r.exists_compare=+!!b;r.change_status=!b?'新增持股':!a?'移除持股':r.delta_shares_held>0?'股數增加':r.delta_shares_held<0?'股數減少':Math.abs(r.delta_weight_pct)>1e-10?'權重變化':'無明顯變化';r.abs_delta_shares_held=r.delta_shares_held===null?null:Math.abs(r.delta_shares_held);r.abs_delta_weight_pct=r.delta_weight_pct===null?null:Math.abs(r.delta_weight_pct);return r});return out.sort((a,b)=>a.etf.localeCompare(b.etf)||a.change_status.localeCompare(b.change_status)||(b.abs_delta_shares_held??-1)-(a.abs_delta_shares_held??-1)||(b.abs_delta_weight_pct??-1)-(a.abs_delta_weight_pct??-1))}
function summary(rs){let m=new Map();const status={'新增持股':'新增持股數','移除持股':'移除持股數','股數增加':'股數增加檔數','股數減少':'股數減少檔數','權重變化':'權重變化但股數不變檔數','無明顯變化':'無明顯變化檔數'};for(const r of rs){if(!m.has(r.etf))m.set(r.etf,{etf:r.etf,'持股數_compare':0,'持股數_today':0,...Object.fromEntries(Object.values(status).map(s=>[s,0])),'總權重_compare(%)':0,'總權重_today(%)':0,'總權重變化(pp)':0,'總市值_compare(USD)':0,'總市值_today(USD)':0,'總市值變化(USD)':0});let a=m.get(r.etf);a['持股數_compare']+=r.exists_compare;a['持股數_today']+=r.exists_today;if(status[r.change_status])a[status[r.change_status]]++;for(const [x,y] of [['總權重_compare(%)','weight_pct_compare'],['總權重_today(%)','weight_pct_today'],['總權重變化(pp)','delta_weight_pct'],['總市值_compare(USD)','market_value_usd_compare'],['總市值_today(USD)','market_value_usd_today'],['總市值變化(USD)','delta_market_value_usd']])a[x]+=r[y]??0}return [...m.values()]}
function top(rs,field,asc=false){let counts=new Map();return rs.filter(r=>r[field]!==null&&r[field]!==0&&(field!=='delta_shares_held'||(asc?r[field]<0:r[field]>0))).sort((a,b)=>a.etf.localeCompare(b.etf)||(asc?a[field]-b[field]:b[field]-a[field])).filter(r=>{let n=(counts.get(r.etf)||0)+1;counts.set(r.etf,n);return n<=30})}
// Archive labels never substitute for a row's official as-of date.
function dateKey(value){
  const s=text(value);let y,mo,d,m=s.match(/^(\d{4})[-/]?(\d{1,2})[-/]?(\d{1,2})$/);
  if(m){[,y,mo,d]=m}
  else if((m=s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/))){[,mo,d,y]=m}
  else if((m=s.match(/^([A-Za-z]+) (\d{1,2}), (\d{4})$/))){
    [,mo,d,y]=m;const months=['january','february','march','april','may','june','july','august','september','october','november','december'];
    mo=months.findIndex(v=>v===mo.toLowerCase()||v.slice(0,3)===mo.toLowerCase())+1;
  }else return '';
  const yy=Number(y),mm=Number(mo),dd=Number(d),x=new Date(Date.UTC(yy,mm-1,dd));
  return x.getUTCFullYear()===yy&&x.getUTCMonth()===mm-1&&x.getUTCDate()===dd?String(yy)+String(mm).padStart(2,'0')+String(dd).padStart(2,'0'):'';
}
function verifiedRows(rows,date,kind){let groups=new Map(),col=kind==='holdings'?'holding_asof':'meta_asof',target=dateKey(date);for(const r of rows){let k=(kind==='leveraged'?text(r.issuer)+'\0':'')+text(r.etf);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r)}let accepted=[],excluded=[];for(const rs of groups.values()){if(target&&text(rs[0].etf)&&rs.every(r=>dateKey(r[col])===target))accepted.push(...rs);else excluded.push(text(rs[0].etf))}return {rows:accepted,excluded:[...new Set(excluded)].sort()}}
function defaultDates(dates){const full=d=>!!(d.meta&&d.holdings&&d.leveraged);const ordered=[...dates].sort((a,b)=>b.date.localeCompare(a.date));let a=ordered.find(full)||ordered.find(d=>d.meta&&d.leveraged)||ordered[0];if(!a)return [];let older=ordered.filter(d=>d.date<a.date),b=older.find(full)||older.find(d=>['meta','holdings','leveraged'].some(k=>a[k]&&d[k]))||older[0];if(!b&&ordered.length>1){a=ordered[0];b=ordered[1]}return [a,b]}
function commonHoldings(today,compare){let a=new Set(today.map(r=>r.etf)),b=new Set(compare.map(r=>r.etf));return {today:today.filter(r=>b.has(r.etf)),compare:compare.filter(r=>a.has(r.etf)),missing:[...new Set([...a,...b])].filter(t=>!a.has(t)||!b.has(t)).sort()}}

// The latest view is a mixed-date display only. The actual group date stays
// unchanged and a carried-forward row is not a new day's price or flow.
function verifiedLatestRows(rows,reference,kind){
  const target=dateKey(reference),col=kind==='holdings'?'holding_asof':'meta_asof',groups=new Map();
  for(const r of rows){
    const k=(kind==='leveraged'?text(r.issuer)+'\0':'')+text(r.etf);
    if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r);
  }
  const accepted=[],excluded=[];
  for(const rs of groups.values()){
    const d=dateKey(rs[0][col]);
    if(target&&d&&d<=target&&text(rs[0].etf)&&rs.every(r=>dateKey(r[col])===d))accepted.push(...rs);
    else excluded.push(text(rs[0].etf));
  }
  return {rows:accepted,excluded:[...new Set(excluded)].sort()};
}
function latestState(day,reference){
  const d=dateKey(day),ref=dateKey(reference);
  return !d?'缺最新資料':d===ref?'最新交易日':'沿用較早資料';
}
function comparisonState(today,compare,selected){
  const a=dateKey(today),b=dateKey(compare),target=dateKey(selected);
  if(!a)return '缺最新資料';
  if(!b||!target||b>target)return '缺比較日資料';
  if(a===b)return '同日資料，暫不計變化';
  if(a<b)return '最新資料早於比較日，暫不比較';
  return b<target?'可比較（比較日往前補齊）':'可比較';
}
function comparable(status){return status==='可比較'||status==='可比較（比較日往前補齊）'}
// A comparison group uses the latest verified date at or before the requested day.
function groupId(r,kind){return (kind==='leveraged'?text(r.issuer)+'\0':'')+text(r.etf)}
function defaultBaseline(dates,manifest){
  const verified=new Set(['meta','holdings','leveraged'].flatMap(k=>Object.values(manifest.history[k]).flat()));
  return dates.filter(d=>d.date<manifest.date&&verified.has(d.date)).sort((a,b)=>b.date.localeCompare(a.date))[0]||dates.find(d=>d.date===manifest.date);
}
function comparisonPlan(rows,history,selected,kind){
  const target=dateKey(selected),plan=new Map();
  for(const id of new Set(rows.map(r=>groupId(r,kind)))){
    const available=Object.hasOwn(history||{},id)?history[id]:[];
    const d=available.filter(v=>dateKey(v)&&dateKey(v)<=target).map(dateKey).sort().at(-1);
    if(d){if(!plan.has(d))plan.set(d,new Set());plan.get(d).add(id)}
  }
  return plan;
}
function clearDeltas(r){
  for(const k of Object.keys(r))if(k.startsWith('delta_')||k.startsWith('abs_delta_'))r[k]=null;
  return r;
}
function sortShares(rs){
  return rs.sort((a,b)=>{
    const x=a.delta_shares_outstanding_pct,y=b.delta_shares_outstanding_pct,xf=Number.isFinite(x),yf=Number.isFinite(y);
    return xf&&yf?y-x:xf?-1:yf?1:0;
  });
}
function compareLatestMeta(t,c,reference,selected,lev=false){
  const rows=compareMeta(t,c,lev).filter(r=>dateKey(r.meta_asof_today));
  for(const r of rows){
    r.latest_status=latestState(r.meta_asof_today,reference);
    r.comparison_status=comparisonState(r.meta_asof_today,r.meta_asof_compare,selected);
    if(!comparable(r.comparison_status))clearDeltas(r);
  }
  return sortShares(rows);
}
function byETF(rows){
  const groups=new Map();
  for(const r of rows){
    const k=text(r.etf);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r);
  }
  return groups;
}
function compareLatestHoldings(t,c,reference,selected){
  const A=byETF(t),B=byETF(c),out=[];
  for(const etf of [...A.keys()].sort()){
    const today=A.get(etf)||[],compare=B.get(etf)||[];
    const td=text(today[0]?.holding_asof),cd=text(compare[0]?.holding_asof);
    const status=comparisonState(td,cd,selected);
    // For unavailable comparisons show the latest whole holdings group,
    // without labelling every position as a new or liquidated holding.
    const detail=compareHoldings(today,compare).filter(r=>comparable(status)||r.exists_today);
    for(const r of detail){
      r.snapshot_asof_today=td;r.snapshot_asof_compare=cd;
      r.latest_status=latestState(td,reference);r.comparison_status=status;
      if(!comparable(status)){
        r.change_status=status;
        clearDeltas(r);
      }
      out.push(r);
    }
  }
  return out;
}
function latestSummary(rs){
  const by=byETF(rs);
  return summary(rs).map(r=>{
    const first=by.get(r.etf)[0];
    for(const k of ['snapshot_asof_today','snapshot_asof_compare','latest_status','comparison_status'])r[k]=first[k];
    if(!comparable(first.comparison_status)){
      for(const k of ['新增持股數','移除持股數','股數增加檔數','股數減少檔數','權重變化但股數不變檔數','無明顯變化檔數','總權重變化(pp)','總市值變化(USD)'])r[k]=null;
      if(!first.snapshot_asof_compare)for(const k of ['持股數_compare','總權重_compare(%)','總市值_compare(USD)'])r[k]=null;
      if(!first.snapshot_asof_today)for(const k of ['持股數_today','總權重_today(%)','總市值_today(USD)'])r[k]=null;
    }
    return r;
  });
}

const auditTail=['latest_status','comparison_status','source_meta_asof_today','source_meta_asof_compare','source_holding_asof_today','source_holding_asof_compare','source_page_asof_today','source_page_asof_compare','snapshot_asof_today','snapshot_asof_compare'];
function orderedColumns(keys,preferred){
  const cols=[...new Set([...preferred.filter(k=>keys.includes(k)),...keys])];
  return [...cols.filter(k=>!auditTail.includes(k)),...auditTail.filter(k=>cols.includes(k))];
}
g.ETFCompare={defaultBaseline,groupId,comparisonPlan,orderedColumns,comparable,num,parseCSV,compareMeta,compareHoldings,summary,top,commonHoldings,verifiedRows,defaultDates,verifiedLatestRows,compareLatestMeta,compareLatestHoldings,latestSummary};
})(typeof globalThis!=='undefined'?globalThis:window);
