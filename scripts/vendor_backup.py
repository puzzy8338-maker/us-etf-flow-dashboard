"""Opt-in, licensed exact-date ETF fallback. Never publish API keys or raw feeds.

History stage 1 starts 2026-06-25. Bulk repair ends 2026-12-31; daily
repair uses only the most recent five completed sessions, on/after that start.
No provider is enabled without both credentials and public reuse approval.
"""
import json
import math
import os
from datetime import datetime
from urllib.parse import urlparse
import requests
import archive
import ssga_xl as ss
import pandas as pd

START='20260625'
END='20261231'
PROVIDERS=('equibles','factset','ortex','sparcero')
KEYS={'equibles':'EQUIBLES_API_KEY','factset':'FACTSET_ETF_FEED_TOKEN',
      'ortex':'ORTEX_API_KEY','sparcero':'SPARCERO_API_KEY'}
LIMITS={'equibles':12,'factset':1,'ortex':8,'sparcero':1}
METRICS=('nav','aum_usd','shares_outstanding')
HOMES={'equibles':'https://equibles.com/','factset':'https://www.factset.com/',
       'ortex':'https://www.ortex.com/','sparcero':'https://etfs.sparcero.com/'}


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


def meta(t,d,provider,values,now):
    row={'etf':t,'meta_asof':ss.iso(d),'source_meta_asof':ss.iso(d),
         'meta_source':'backup_'+provider,'provider':provider,'source_url':HOMES[provider],
         'fetched_at_taipei':now.astimezone(ss.TAIPEI).isoformat(timespec='seconds')}
    for f,v in values.items():
        x=num(v,True,f=='shares_outstanding')
        if f in METRICS and x is not None:
            row[f]=x
            prefix='aum' if f=='aum_usd' else f
            row[prefix+'_source']='backup_'+provider
            row[prefix+'_asof']=ss.iso(d)
            row[prefix+'_source_url']=HOMES[provider]
    return row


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
            # Later official fields supersede a third-party fallback.
            if f not in missing(prior) and not (
                field_source(prior,f).startswith('backup_') and not field_source(new,f).startswith('backup_')):
                continue
            prefix='aum' if f=='aum_usd' else f
            out[f]=new[f]
            out[prefix+'_source']=field_source(new,f)
            out[prefix+'_asof']=new.get(prefix+'_asof') or new['meta_asof']
            out[prefix+'_source_url']=new.get(prefix+'_source_url') or new.get('source_url','')
    if all(f not in missing(out) for f in METRICS):
        if abs(float(out['nav'])*float(out['shares_outstanding'])-float(out['aum_usd']))>float(out['aum_usd'])*.02:
            return prior
    return out


def full_holdings(t,d,p,items,count,now,weight_factor=1):
    """Accept explicitly complete portfolio only, never top-N or equity-only."""
    if not isinstance(items,list) or not items or len(items)!=count: return []
    records=[]
    for x in items:
        if not isinstance(x,dict) or not (x.get('name') or x.get('ticker') or x.get('isin')):return []
        q,w,mv=(num(x.get(k)) for k in ('shares','weight','value'))
        if None in (q,w,mv) or x.get('valueCurrency','USD')!='USD':return []
        records.append(dict(etf=t,holding_asof=ss.iso(d),source_holding_asof=ss.iso(d),
            ticker=str(x.get('ticker') or ''),name=str(x.get('name') or ''),
            isin=str(x.get('isin') or ''),cusip=str(x.get('cusip') or ''),
            shares_held=q,weight_pct=w*weight_factor,market_value_usd=mv,
            asset_class=str(x.get('assetClass') or ''),sector=str(x.get('sector') or ''),
            holding_source='backup_'+p,source_url=HOMES[p],
            fetched_at_taipei=now.astimezone(ss.TAIPEI).isoformat(timespec='seconds')))
    if not 95<=sum(r['weight_pct'] for r in records)<=105:return []
    return records


class Client:
    def __init__(self,now=None,env=None):
        self.now=now or datetime.now(ss.TAIPEI)
        self.env=os.environ if env is None else env
        approved={s.strip().lower() for s in self.env.get('ETF_BACKUP_PUBLIC_PROVIDERS','').split(',')}
        self.active={p for p in PROVIDERS if p in approved and self.env.get(KEYS[p])}
        self.used=dict.fromkeys(PROVIDERS,0);self.blocked=set();self.cache={}
        self.errors=[]
        try:self.isins=json.loads(self.env.get('ETF_BACKUP_ISIN_MAP','{}'))
        except ValueError:self.isins={}
        if not isinstance(self.isins,dict):self.isins={}
        # Previously verified issuer CUSIPs / ISINs; other fund IDs must be
        # supplied through the variable from official fund facts.
        self.isins={'CIBR':'US33734X8469','HACK':'US0321086649','BUG':'US37954Y3844',**self.isins}
        self.session=requests.Session()

    def get(self,p,url,params=None,headers=None):
        if p not in self.active or p in self.blocked:return None
        # Default small budget; respect plan rates and never retry 429. No
        # redirects and no request URL/body/exception details in public logs.
        if self.used[p]>=LIMITS[p]:return None
        self.used[p]+=1
        try:
            r=self.session.get(url,params=params,headers=headers,timeout=(10,25),allow_redirects=False)
            if r.status_code in (401,402,403,429):
                self.blocked.add(p);self.errors.append(f'{p}: HTTP {r.status_code}; suspended for this run')
                return None
            if r.status_code!=200:
                self.errors.append(f'{p}: HTTP {r.status_code}');return None
            j=r.json()
            return j if isinstance(j,dict) else None
        except (requests.RequestException,ValueError):
            self.errors.append(f'{p}: request or JSON failed');return None

    def equity_range(self,p,t,days):
        cache=(p,t,tuple(days))
        if cache in self.cache:return self.cache[cache]
        a,b=days[0],days[-1];start,end=ss.iso(a).replace('/','-'),ss.iso(b).replace('/','-')
        rows={}
        if p=='equibles':
            j=self.get(p,f'https://api.equibles.com/v1/etfs/{t}/nav',
                {'startDate':start,'endDate':end,'limit':100},
                {'Authorization':'Bearer '+self.env[KEYS[p]]}) or {}
            if j.get('ticker')==t and not j.get('meta',{}).get('hasMore'):
                for x in j.get('data',[]):
                    d=archive.datekey(x.get('date'))
                    if d in days and x.get('currency')=='USD':
                        rows[d]=meta(t,d,p,{'nav':x.get('navPerShare'),'shares_outstanding':x.get('sharesOutstanding')},self.now)
        elif p=='ortex':
            j=self.get(p,f'https://api.ortex.com/api/v11/enterprise/stock/US/{t}/etf/history/',
                {'from_date':start,'to_date':end},{'Ortex-Api-Key':self.env[KEYS[p]]}) or {}
            data=j.get('data',[])
            if (j.get('instrument',{}).get('ticker')==t and not j.get('ignored') and
                    not j.get('pagination',{}).get('next')):
                for x in data:
                    d=archive.datekey(x.get('date'))
                    if d in days and x.get('currency')=='USD':
                        values={f:x.get(k) for f,k,origin in (
                            ('nav','nav','navOrigin'),('shares_outstanding','sharesOutstanding','sharesOrigin'),
                            ('aum_usd','netAssets','assetsOrigin')) if str(x.get(origin,'')).lower()=='reported'}
                        rows[d]=meta(t,d,p,values,self.now)
        elif p=='sparcero':
            isin=self.isins.get(t)
            if isinstance(isin,str) and len(isin)==12:
                j=self.get(p,'https://etfs.sparcero.com/api/1.0/cgi/shares-outstanding/',
                    {'isin':isin,'api_key':self.env[KEYS[p]]}) or {}
                for day,x in j.get('sharesOutstanding',{}).items():
                    d=archive.datekey(day)
                    if d in days and x.get('approximateDate') is False and x.get('isCalculated') is False:
                        rows[d]=meta(t,d,p,{'shares_outstanding':x.get('sharesOutstanding')},self.now)
        elif p=='factset':
            # The commercial ETF dataset schema depends on entitlement.
            # This adapter requires an authorized normalized private HTTPS feed.
            j=self.factset(t,start,end,'meta')
            for x in j.get('data',[]):
                d=archive.datekey(x.get('date'))
                if d in days and x.get('currency')=='USD' and isinstance(x.get('reportedFields'),list):
                    rows[d]=meta(t,d,p,{f:x.get(f) for f in METRICS if f in x['reportedFields']},self.now)
        self.cache[cache]=rows;return rows

    def factset(self,t,start,end,kind):
        url=self.env.get('FACTSET_ETF_FEED_URL','')
        u=urlparse(url)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment:return {}
        j=self.get('factset',url,{'ticker':t,'startDate':start,'endDate':end,'kind':kind},
                   {'Authorization':'Bearer '+self.env[KEYS['factset']]}) or {}
        return j if j.get('ticker')==t and j.get('verified') is True and j.get('complete') is True else {}

    def holdings(self,p,t,d):
        day=ss.iso(d).replace('/','-')
        if p=='equibles':
            j=self.get(p,f'https://api.equibles.com/v1/etfs/{t}/holdings',
                {'date':day,'view':'daily','limit':500},{'Authorization':'Bearer '+self.env[KEYS[p]]}) or {}
            if (j.get('ticker')!=t or archive.datekey(j.get('reportPeriodDate'))!=d or
                j.get('holdingsCoverage')!='sponsorFile' or j.get('dateIsCapture') is True or
                j.get('revisionProven') is False or j.get('swapCollateral') is True or
                str(j.get('weightBasis','')).lower()=='exposure' or
                j.get('meta',{}).get('hasMore')):return []
            items=[dict(name=x.get('name'),ticker=x.get('filedTicker') or x.get('ticker'),isin=x.get('isin'),
                cusip=x.get('cusip'),shares=x.get('balance'),weight=x.get('weightPercent'),
                value=x.get('marketValue'),valueCurrency=x.get('valueCurrency') or x.get('netAssetsCurrency'),
                sector=x.get('sector'),assetClass=x.get('assetCategory')) for x in j.get('data',[])]
            return full_holdings(t,d,p,items,j.get('totalHoldings'),self.now)
        if p=='ortex':
            j=self.get(p,f'https://api.ortex.com/api/v11/enterprise/stock/US/{t}/etf/holdings/',
                {'from_date':day,'to_date':day},{'Ortex-Api-Key':self.env[KEYS[p]]}) or {}
            data=j.get('data',[]);page=j.get('pagination',{})
            if (j.get('instrument',{}).get('ticker')!=t or j.get('ignored') or page.get('next') or
                not data or not all(archive.datekey(x.get('asOfDate'))==d for x in data)):return []
            items=[dict(name=x.get('holdingName'),ticker=x.get('holdingTicker'),isin=x.get('holdingIsin'),
                shares=x.get('shares'),weight=x.get('weight'),value=x.get('marketValue'),
                assetClass=x.get('assetClass')) for x in data]
            return full_holdings(t,d,p,items,page.get('totalRows'),self.now,100)
        if p=='sparcero':
            isin=self.isins.get(t)
            if not isinstance(isin,str) or len(isin)!=12:return []
            j=self.get(p,'https://etfs.sparcero.com/api/1.0/cgi/holdings/',
                {'isin':isin,'api_key':self.env[KEYS[p]]}) or {}
            if archive.datekey(j.get('asOfDate'))!=d or j.get('isDateApproximative') is not False:return []
            items=[dict(name=x.get('name'),ticker=x.get('ticker'),shares=x.get('sharesHeld'),
            weight=x.get('weight'),value=x.get('marketValue'),valueCurrency=x.get('currency'),sector=x.get('sector'))
            for x in j.get('holdings',[])]
            return full_holdings(t,d,p,items,len(items),self.now)
        if p=='factset':
            j=self.factset(t,day,day,'holdings')
            if archive.datekey(j.get('date'))!=d or j.get('coverage')!='full' or j.get('currency')!='USD':return []
            return full_holdings(t,d,p,j.get('data'),j.get('count'),self.now)
        return []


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


def repair(parts,tickers,days,now,client=None):
    """Perform a missing-only bounded repair. parts are official rows first."""
    client=client or Client(now)
    days=[d for d in sorted(set(days)) if d>=START and ss.completed_session(d,now)]
    if not days or not client.active:return {'active':sorted(client.active),'requests':client.used,'errors':[]}
    known=load_groups(days)
    current={'meta':{},'holdings':{}}
    for kind in current:
        col='meta_asof' if kind=='meta' else 'holding_asof'
        for frame in parts[kind]:
            for (t,d),group in frame.groupby(['etf',frame[col].map(archive.datekey)]):
                rows=group.astype(object).where(group.notna(),'').to_dict('records')
                current[kind][(t,d)]=rows
                if d not in days:continue
                old=known[kind].get((t,d),[])
                # Don't downgrade archived more complete metadata.
                if kind=='meta' and old:
                    # Use a complete same-date official row when available,
                    # while retaining missing verified archive values.
                    row=merge_meta(rows[0],old[0],d)
                    if not row:row=rows[0]
                    known[kind][(t,d)]=[row]
                else:known[kind][(t,d)]=rows
    # Recent dates first, missing share counts first; one range query per fund.
    for p in PROVIDERS:
        if p not in client.active:continue
        ticker_order=sorted(tickers,key=lambda t:(-sum('shares_outstanding' in missing(
            known['meta'].get((t,d),[{}])[0]) for d in days),t))
        # Reserve calls for holdings. One-call plans alternate by run hour.
        meta_budget=max(1,LIMITS[p]//2) if LIMITS[p]>1 else (1 if now.hour%2==0 else 0)
        for t in ticker_order:
            if client.used[p]>=meta_budget or p in client.blocked:break
            needed=[d for d in days if missing(known['meta'].get((t,d),[{}])[0])]
            if needed:
                try:rows=client.equity_range(p,t,needed[-20:])
                except (TypeError,ValueError,KeyError,AttributeError):client.errors.append(p+': invalid response schema');continue
                for d,new in rows.items():
                    old=known['meta'].get((t,d),[{}])[0]
                    if not any(f not in missing(new) for f in missing(old)):continue
                    merged=merge_meta(old,new,d)
                    if merged!=old:
                        known['meta'][(t,d)]=[merged];current['meta'][(t,d)]=[merged]
        for d in reversed(days):
            for t in sorted(tickers):
                if client.used[p]>=LIMITS[p] or p in client.blocked:break
                if known['holdings'].get((t,d)):continue
                try:rows=client.holdings(p,t,d)
                except (TypeError,ValueError,KeyError,AttributeError):client.errors.append(p+': invalid holdings schema');continue
                if rows:known['holdings'][(t,d)]=rows;current['holdings'][(t,d)]=rows
    for kind,groups in current.items():
        parts[kind]=[pd.DataFrame([r for rs in groups.values() for r in rs])] if groups else []
    return {'active':sorted(client.active),'requests':client.used,'errors':client.errors}
