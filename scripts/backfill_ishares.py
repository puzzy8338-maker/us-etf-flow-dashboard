"""Exact-day IY?/IX? history import from official iShares endpoints.
Local-dir mode is for previously downloaded verified source files; no raw file
is published to the GitHub repo. No forward fill, no date substitution.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import gzip
import json
import time
import threading
import pandas as pd
import archive
import ishares_sector as a

LOCK=threading.Lock()
NEXT=0.


def throttle():
    global NEXT
    with LOCK:
        now=time.monotonic()
        slot=max(now,NEXT);NEXT=slot+.5
    time.sleep(max(0,slot-time.monotonic()))


def requested_sessions(start,end,now):
    start,end=a.key(start),a.key(end)
    if not start or not end or start>end:raise ValueError('invalid date range')
    return [d.strftime('%Y%m%d') for d in pd.date_range(pd.Timestamp(start),pd.Timestamp(end))
            if a.verified_session(d.strftime('%Y%m%d'),now)]


def attach_official_aum(frame,ticker,facts):
    # Historical file gives exact shares and NAV; optionally replace the AUM
    # approximation only when official AUM AND shares are the exact same date.
    a.check_product(facts,ticker)
    fp=a.points(facts,'keyFundFacts','default')
    net,so=fp.get('totalNetAssetsFundLevel',{}),fp.get('sharesOutstanding',{})
    d=a.key(net.get('asOfDate'));sv=a.number(so.get('value'));nv=a.number(net.get('value'))
    if not d or d!=a.key(so.get('asOfDate')) or sv is None or nv is None or nv<=0:return frame
    idx=frame.index[frame.meta_asof.map(a.key).eq(d)&frame.shares_outstanding.eq(sv)]
    if len(idx):
        frame.loc[idx,'aum_usd']=nv;frame.loc[idx,'aum_source']=a.AUM_OFFICIAL
        frame.loc[idx,'aum_source_url']=a.data_url(ticker,'keyFundFacts')
        frame.loc[idx,'note']='Official Historical NAV and shares; exactly same-day official Net Assets of Fund.'
        frame.loc[idx,'cusip']=a.clean(fp.get('cusip',{}).get('value'))
    return frame


def backfill(start,end,tickers=None,local_dir=None,now=None):
    now=now or datetime.now(a.TZ)
    sessions=requested_sessions(start,end,now)
    if not sessions:raise ValueError('No completed NYSE sessions in requested range')
    tickers=tuple(dict.fromkeys(tickers or a.TICKERS))
    if not set(tickers).issubset(a.TICKERS):raise ValueError('Only the verified 18 IY?/IX? funds are supported')
    local_dir=Path(local_dir) if local_dir else None
    collected={'meta':[],'holdings':[]};errors=[]
    def request(ticker):
        try:
            if local_dir:
                raw=(local_dir/f'{ticker}_fund.xls').read_bytes()
            else:
                throttle();raw=a.get(a.history_url(ticker),ticker).content
            frame=a.parse_history(raw,ticker,now,sessions[0],sessions[-1])
            if frame.empty:raise ValueError('no exact historical NAV/shares rows')
            if local_dir and (local_dir/f'{ticker}_facts.json').exists():
                try:frame=attach_official_aum(frame,ticker,json.loads((local_dir/f'{ticker}_facts.json').read_bytes()))
                except Exception as e:print(f'{ticker} AUM validation: {e}')
            return ticker,frame,None
        except Exception as e:return ticker,None,str(e)
    with ThreadPoolExecutor(max_workers=3 if not local_dir else 2) as pool:
        for t,frame,error in pool.map(request,tickers):
            if error:errors.append({'etf':t,'kind':'meta','error':error})
            else:
                collected['meta'].append(frame)
                print('Historical meta',t,len(frame),flush=True)
    def holding(pair):
        t,d=pair
        try:
            if local_dir:
                raw=gzip.decompress((local_dir/'dated'/f'{t}_{d}.json.gz').read_bytes())
                df=a.parse_holdings(json.loads(raw),t,now,d,a.data_url(t,'holdings.all',d),sha256(raw).hexdigest())
            else:
                throttle();df=a.fetch_holdings(t,d,now)
            return t,d,df,None
        except Exception as e:return t,d,None,str(e)
    with ThreadPoolExecutor(max_workers=3 if not local_dir else 2) as pool:
        for t,d,frame,error in pool.map(holding,[(t,d) for d in sessions for t in tickers]):
            if error:
                if local_dir and isinstance(error,str) and 'No such file' in error:
                    error='No verified exact-date official holdings response was saved (not imputed)'
                errors.append({'etf':t,'kind':'holdings','date':d,'error':error})
            else:collected['holdings'].append(frame)
    coverage={}
    with TemporaryDirectory() as tmp:
        for kind,parts in collected.items():
            col='meta_asof' if kind=='meta' else 'holding_asof'
            if not parts:
                coverage[kind]={'groups':0,'rows':0,'dates_by_etf':{}}
                continue
            df=pd.concat(parts,ignore_index=True)
            counts={t:sorted({a.key(v) for v in g[col]}) for t,g in df.groupby('etf')}
            coverage[kind]={'groups':sum(map(len,counts.values())),'rows':len(df),'dates_by_etf':counts,
                            'missing_by_etf':{t:[d for d in sessions if d not in counts.get(t,[])] for t in tickers}}
            for d,g in df.groupby(df[col].map(a.key)):
                if d not in sessions:raise ValueError('unverified target day')
                (Path(tmp)/archive.snapshot_filename(kind,d)).write_bytes(g.to_csv(index=False,lineterminator='\n').encode('utf-8-sig'))
        outcome=archive.import_dir(tmp,protect=True)
        if any(x['status']=='invalid' for x in outcome):
            raise RuntimeError(f'Archive date validation failed: {outcome}')
    archive.build_index()
    result={'requested_start':sessions[0],'requested_end':sessions[-1],'requested_sessions':sessions,
            'tickers':list(tickers),'completed_at_taipei':now.isoformat(timespec='seconds'),
            'status':'partial' if errors or any(v for c in coverage.values() for v in c.get('missing_by_etf',{}).values()) else 'complete',
            'coverage':coverage,'errors':errors,'archive_updates':outcome,
            'policy':'Only exact official completed-session dates; NAV and shares from Historical worksheet; full holdings via dated official holdings.all API. AUM is explicitly estimated unless independently verified same date.'}
    name=f'ishares_iy_ix_backfill_{sessions[0]}_{sessions[-1]}.json'
    (archive.DATA/name).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Coverage:',{k:(v['groups'],v['rows']) for k,v in coverage.items()},'errors',len(errors),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--start',required=True);p.add_argument('--end',required=True)
    p.add_argument('--tickers',default=','.join(a.TICKERS))
    p.add_argument('--local-dir',type=Path,help='local approved source downloads, not part of repo')
    args=p.parse_args()
    backfill(args.start,args.end,[t.strip().upper() for t in args.tickers.split(',') if t.strip()],args.local_dir)
