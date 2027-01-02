"""One-time, resumable, issuer-first history for every tracked normal ETF.

Only 2026-06-25 to 2026-12-31 completed sessions. Existing groups stay intact.
Failures and genuinely unavailable dates are reported rather than synthesized.
"""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import json
import time
import requests
import pandas as pd
import archive
import collector as c
import ssga_xl as ss
import ishares_sector as ih
import four_etfs as f
import cybersecurity as cy
import vendor_backup as v
from backfill_ishares import throttle

REPORT='phase1-coverage.json'


class PublicSources:
    def __init__(self):
        self.blocked=set()
        self.failures={}
    def get(self,host,url,ticker=None):
        if host in self.blocked:raise RuntimeError('issuer suspended for this run')
        throttle()
        headers={'User-Agent':'Mozilla/5.0',
                 'Accept':'application/json,application/vnd.ms-excel,*/*'}
        if ticker in ih.PAGES:
            headers.update({'Referer':ih.PAGES[ticker],'x-application-id':'pp-ui-csr'})
        if host=='invesco':headers['Referer']=f.PAGE['PPA']
        r=requests.get(url,headers=headers,timeout=(10,30))
        if r.status_code in (403,429):
            self.blocked.add(host)
        r.raise_for_status()
        return r


def coverage(groups,tickers,days):
    result={}
    for t in tickers:
        dates={}
        for metric in (*v.METRICS,'holdings'):
            dates[metric]=[d for d in days if
                (bool(groups['holdings'].get((t,d))) if metric=='holdings' else
                 metric not in v.missing(groups['meta'].get((t,d),[{}])[0]))]
        result[t]={k:{'covered':len(ds),'missing':[d for d in days if d not in ds]} for k,ds in dates.items()}
    return result


def run():
    now=datetime.now(ss.TAIPEI)
    days=v.session_dates(now,v.START,v.END);tickers=sorted(set(c.parse_ticker_list(c.DEFAULT_ETF_TICKERS)))
    known=v.load_groups(days)
    errors=[];src=PublicSources()
    initial=coverage(known,tickers,days)
    data={'meta':{},'holdings':{}}
    def record(kind,t,frame):
        if frame is None or frame.empty:return
        col='meta_asof' if kind=='meta' else 'holding_asof'
        for d,g in frame.groupby(frame[col].map(archive.datekey)):
            if d not in days or set(g['etf'])!={t}:continue
            old=known[kind].get((t,d),[])
            if kind=='holdings' and old:continue
            rows=g.astype(object).where(g.notna(),'').to_dict('records')
            if kind=='meta':
                if len(rows)!=1 or (old and not v.missing(old[0])):continue
                if old:
                    # Same-date historical primary values are preferred;
                    # preserve a valid preexisting field if source lacks it.
                    row=v.merge_meta(rows[0],old[0],d)
                    if not row or all(x in v.missing(row) for x in v.METRICS):continue
                    if old and len(v.missing(row))>=len(v.missing(old[0])):continue
                    rows=[row]
            data[kind][(t,d)]=rows
    def attempt(kind,t,call):
        try:record(kind,t,call())
        except Exception as e:
            errors.append({'etf':t,'kind':kind,'message':str(e)[:250]})
    def commit_batch():
        with TemporaryDirectory() as tmp:
            for kind,groups in data.items():
                for d in sorted({d for t,d in groups}):
                    rows=[r for (t,gd),rs in groups.items() if gd==d for r in rs]
                    if rows:(Path(tmp)/archive.snapshot_filename(kind,d)).write_bytes(archive.csv_bytes(rows))
            outcome=archive.import_dir(tmp,protect=True)
            if any(r['status']=='invalid' for r in outcome):raise RuntimeError('Invalid official archive batch')
        for g in data.values():g.clear()
    def missing_meta(t):return any(v.missing(known['meta'].get((t,d),[{}])[0]) for d in days)

    # Official bulk files: each contains many dates instead of requiring 132 calls.
    for t in tickers:
        if not missing_meta(t):continue
        if t in ih.PRODUCTS:
            attempt('meta',t,lambda t=t:ih.parse_history(src.get('ishares',ih.history_url(t),t).content,t,now,v.START,v.END))
        elif t in ss.HISTORY_TICKERS:
            attempt('meta',t,lambda t=t:pd.DataFrame(ss.parse_nav_history_rows(src.get('ssga',ss.nav_url(t)).content,t,now,start=v.START,end=v.END)))
        elif t=='PPA':
            attempt('meta',t,lambda:f.parse_ppa_nav(src.get('invesco',f.PPA_NAV).json(),now,v.START,v.END))
        elif t=='BOTZ':
            def botz():
                import csv,io
                url=f.BOTZ_BR+'?download_data=true'
                rr=csv.DictReader(io.StringIO(src.get('globalx_br',url).content.decode('utf-8-sig')))
                if not {'ticker','date','nav','net_assets','shares_outstanding','volume'}.issubset(rr.fieldnames or []):
                    raise ValueError('official trading history schema mismatch')
                seen=set();frames=[]
                for r in rr:
                    if r['ticker']!='BOTZ':raise ValueError('official history identity mismatch')
                    d=archive.datekey(r['date'])
                    if d not in days or v.num(r['volume']) is None:continue
                    if d in seen:raise ValueError('duplicate session in official history')
                    seen.add(d)
                    if any(v.num(r[k],True,k=='shares_outstanding') is None for k in ('nav','net_assets','shares_outstanding')):continue
                    frames.append(f.meta('BOTZ',d,'globalx_official_trading_history',url,r['nav'],r['shares_outstanding'],r['net_assets'],now,
                           note='Directly published issuer trading history; no inferred shares.'))
                return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()
            attempt('meta',t,botz)
    if 'GLD' in tickers:
        attempt('holdings','GLD',lambda:f.parse_gld_gold(src.get('gld',f.GLD_ARCHIVE).content,now,v.START,v.END))
    commit_batch()
    # Commit metadata even if an issuer's historical holdings service is unavailable.
    # Missing-only dated holdings, shared global request pacing. Work in date
    # batches to keep memory bounded and make workflow re-runs resumable.
    deadline=time.monotonic()+65*60
    for i in range(0,len(days),7):
        batch=days[i:i+7]
        if time.monotonic()>deadline:
            errors.append({'kind':'holdings','message':'bounded time budget reached; rerun to continue missing dates'})
            break
        tasks=[(t,d) for d in batch for t in tickers if t in ih.PRODUCTS and
               not known['holdings'].get((t,d)) and 'ishares' not in src.blocked]
        def job(td):
            t,d=td
            try:
                url=ih.data_url(t,'holdings.all',d)
                r=src.get('ishares',url,t)
                return t,d,ih.parse_holdings(r.json(),t,now,d,url),None
            except Exception as e:return t,d,None,str(e)[:250]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for t,d,frame,err in pool.map(job,tasks):
                if err:errors.append({'kind':'holdings','etf':t,'date':d,'message':err})
                else:record('holdings',t,frame)
        # Global X historical CSV is one official path per actual trading date.
        for d in batch:
            if 'BOTZ' in tickers and not known['holdings'].get(('BOTZ',d)) and 'globalx_us' not in src.blocked:
                attempt('holdings','BOTZ',lambda d=d:f.parse_botz_csv(src.get('globalx_us',f.BOTZ_CSV.format(date=d)).content,d,now))
            # Roundhill publishes one official shared file per dated session.
            rt=[t for t in tickers if t in c.ROUNDHILL_PAGE_URLS and not known['holdings'].get((t,d))]
            if not rt or 'roundhill' in src.blocked:continue
            rd=datetime.strptime(d,'%Y%m%d').date()
            url=c._roundhill_holdings_url_from_mmddyyyy(rd.strftime('%m%d%Y'))
            try:
                r=src.get('roundhill',url)
                all_df=c._read_roundhill_csv_dataframe(r.content,required_any=['Account','SecurityName','StockTicker','Weightings'])
            except Exception as e:
                errors.append({'kind':'holdings','issuer':'roundhill','date':d,'message':str(e)[:250]});continue
            for t in rt:
                def roundhill(t=t):
                    g,account=c._filter_roundhill_account_rows(all_df,t)
                    effective,_,_,cd,_=c._resolve_roundhill_holding_date(g,rd,rd)
                    if not cd or effective!=rd:raise ValueError('missing or ambiguous official CSV date')
                    df=c._standardize_roundhill_holdings(g,t,ss.iso(d),url,account)
                    if df.empty or not 95<=pd.to_numeric(df['weight_pct'],errors='coerce').sum()<=105:
                        raise ValueError('incomplete holdings')
                    df['source_holding_asof']=ss.iso(d)
                    df['roundhill_source_filename_date']=ss.iso(d)
                    return df
                attempt('holdings',t,roundhill)
        commit_batch()
        print('Completed historical date batch',batch[0],batch[-1],flush=True)
    # Entitled fallback only; disabled by default for the public repository.
    parts={'meta':[],'holdings':[]}
    backup=v.repair(parts,tickers,days,now)
    with TemporaryDirectory() as tmp:
        for kind,frames in parts.items():
            if not frames:continue
            col='meta_asof' if kind=='meta' else 'holding_asof'
            frame=pd.concat(frames,ignore_index=True)
            for d,g in frame.groupby(frame[col].map(archive.datekey)):
                if d in days:(Path(tmp)/archive.snapshot_filename(kind,d)).write_bytes(archive.csv_bytes(g.astype(object).where(g.notna(),'').to_dict('records')))
        outcome=archive.import_dir(tmp,protect=True)
        if any(r['status']=='invalid' for r in outcome):raise RuntimeError('Invalid licensed archive batch')
    archive.build_index()
    del known
    final=coverage(v.load_groups(days),tickers,days)
    counts={f:sum(final[t][f]['covered'] for t in tickers) for f in (*v.METRICS,'holdings')}
    previous={f:sum(initial[t][f]['covered'] for t in tickers) for f in counts}
    report={'start':v.START,'end':v.END,'completed_sessions':len(days),'tickers':len(tickers),
            'total_possible_per_field':len(days)*len(tickers),'before':previous,'after':counts,
            'new':{f:counts[f]-previous[f] for f in counts},'by_ticker':final,
            'public_issuers_suspended':sorted(src.blocked),'licensed_backup':backup,
            'error_count':len(errors),'errors':errors[:200],
            'notes':['Only exact historical source data; existing rows retained.',
                     'Coverage counts archived dated rows, not confirmation of full issuer portfolios in older legacy files.',
                     'No account-only source used unless credentials and public redistribution approval are configured.',
                     'No historical holding file is invented for issuers that publish only a current snapshot.',
                     'iShares historical AUM remains explicitly labeled NAV × shares estimate, not official net assets.']}
    (archive.DATA/REPORT).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Phase 1 coverage',counts,'before',previous,'errors',len(errors),flush=True)

if __name__=='__main__':run()
