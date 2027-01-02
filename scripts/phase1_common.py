"""Shared local archive/date helpers for the issuer-only phase 1 backfill.
No external network requests, third-party credentials, or data providers.
"""
import math
import archive
import ssga_xl as ss
import pandas as pd

START='20260625'
END='20261231'
METRICS=('nav','aum_usd','shares_outstanding')

def num(v,positive=False,integer=False):
    if v is None or isinstance(v,bool):return None
    try:x=float(v)
    except (TypeError,ValueError):return None
    return x if math.isfinite(x) and (not positive or x>0) and (not integer or x.is_integer()) else None


def session_dates(now,start=START,end=None,recent=None):
    end=end or now.astimezone(ss.NY).strftime('%Y%m%d')
    start=max(start,START)
    if end<start:return []
    dates=[d.strftime('%Y%m%d') for d in pd.date_range(start,end)
           if ss.completed_session(d.strftime('%Y%m%d'),now)]
    return dates[-recent:] if recent else dates


def missing(row):
    return [f for f in METRICS if num(row.get(f),True,f=='shares_outstanding') is None]


def field_source(row,f):
    prefix='aum' if f=='aum_usd' else f
    return str(row.get(prefix+'_source') or row.get('meta_source') or '')


def merge_meta(prior,new,d):
    """Fill blank metrics only. No estimates, no cross-date combinations."""
    if archive.datekey(new.get('meta_asof'))!=d or not prior.get('etf',new.get('etf'))==new.get('etf'):return prior
    if prior and archive.datekey(prior.get('meta_asof'))!=d:return prior
    if prior and archive.present(prior.get('asof_adjustment')):return prior
    out=dict(prior or new)
    if prior:
        for f in METRICS:
            if f in missing(new):continue
            if f not in missing(prior):continue
            prefix='aum' if f=='aum_usd' else f
            out[f]=new[f]
            out[prefix+'_source']=field_source(new,f)
            out[prefix+'_asof']=new.get(prefix+'_asof') or new['meta_asof']
            out[prefix+'_source_url']=new.get(prefix+'_source_url') or new.get('source_url','')
    if all(f not in missing(out) for f in METRICS):
        if abs(float(out['nav'])*float(out['shares_outstanding'])-float(out['aum_usd']))>float(out['aum_usd'])*.02:
            return prior
    return out


def load_groups(days,kinds=('meta','holdings')):
    out={kind:{} for kind in kinds}
    for d in days:
        for kind in out:
            path=archive.DATA/(archive.snapshot_filename(kind,d)+'.gz')
            if path.exists():
                for group in archive.grouped(archive.rows(path),kind).values():
                    col='meta_asof' if kind=='meta' else 'holding_asof'
                    if all(archive.datekey(r.get(col))==d for r in group):
                        out[kind][(group[0]['etf'],d)]=group
    return out


