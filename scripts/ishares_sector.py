"""Dated official iShares IY? / IX? fund data, independent NAV and holdings dates.

No latest snapshot is copied to an earlier day. The product listing identifies
these exact three-letter US-listed funds; unlisted strings are not guessed.
"""
import math
from functools import lru_cache
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from hashlib import sha256
from urllib.parse import urlencode
import pandas as pd
import requests
from lxml import etree
import archive
from ssga_xl import completed_session

TZ=ZoneInfo('Asia/Taipei')
LIST='https://www.ishares.com/us/products/etf-investments'
ROOT='https://www.ishares.com/us/products/'
# Portfolio IDs/slugs verified against the official US ETF investments list.
PRODUCTS={
    'IYC':(239506,'ishares-u-s-consumer-discretionary-etf','iShares U.S. Consumer Discretionary ETF'),
    'IYE':(239507,'ishares-u-s-energy-etf','iShares U.S. Energy ETF'),
    'IYF':(239508,'ishares-u-s-financials-etf','iShares U.S. Financials ETF'),
    'IYG':(239509,'ishares-u-s-financial-services-etf','iShares U.S. Financial Services ETF'),
    'IYH':(239511,'ishares-u-s-healthcare-etf','iShares U.S. Healthcare ETF'),
    'IYJ':(239514,'ishares-u-s-industrials-etf','iShares U.S. Industrials ETF'),
    'IYK':(239505,'ishares-u-s-consumer-staples-etf','iShares U.S. Consumer Staples ETF'),
    'IYM':(239503,'ishares-u-s-basic-materials-etf','iShares U.S. Basic Materials ETF'),
    'IYR':(239520,'ishares-u-s-real-estate-etf','iShares U.S. Real Estate ETF'),
    'IYT':(239501,'ishares-u-s-transportation-etf','iShares U.S. Transportation ETF'),
    'IYW':(239522,'ishares-u-s-technology-etf','iShares U.S. Technology ETF'),
    'IYY':(239513,'ishares-dow-jones-u-s-etf','iShares Dow Jones U.S. ETF'),
    'IYZ':(239523,'ishares-u-s-telecommunications-etf','iShares U.S. Telecommunications ETF'),
    'IXC':(239741,'ishares-global-energy-etf','iShares Global Energy ETF'),
    'IXG':(239742,'ishares-global-financials-etf','iShares Global Financials ETF'),
    'IXJ':(239744,'ishares-global-healthcare-etf','iShares Global Healthcare ETF'),
    'IXN':(239750,'ishares-global-tech-etf','iShares Global Tech ETF'),
    'IXP':(239751,'ishares-global-comm-services-etf','iShares Global Comm Services ETF'),
}
TICKERS=tuple(PRODUCTS)
# Other tracked funds, pinned to the existing official product URLs and fund names.
PRODUCTS.update({
    'SOXX':(239705,'ishares-phlx-semiconductor-etf','iShares Semiconductor ETF'),
    'IGV':(239771,'ishares-north-american-techsoftware-etf','iShares Expanded Tech-Software Sector ETF'),
    'IGM':(239769,'ishares-north-american-tech-etf','iShares Expanded Tech Sector ETF'),
    'IWM':(239710,'ishares-russell-2000-etf','iShares Russell 2000 ETF'),
    'EWT':(239686,'ishares-msci-taiwan-etf-ewt','iShares MSCI Taiwan ETF'),
    'EWJ':(239665,'ishares-msci-japan-etf','iShares MSCI Japan ETF'),
    'EWY':(239681,'ishares-msci-south-korea-etf-ewy','iShares MSCI South Korea ETF'),
    'ARTY':(297905,'ishares-future-ai-tech-etf','iShares Future AI & Tech ETF'),
    'BAI':(339081,'ishares-a-i-innovation-and-tech-active-etf','iShares A.I. Innovation and Tech Active ETF'),
    'IDEF':(343529,'ishares-defense-industrials-active-etf','iShares Defense Industrials and Tech Active ETF'),
    'IETC':(292425,'ishares-us-tech-independence-focused-etf','iShares U.S. Tech Independence Focused ETF'),
    'IDGT':(239770,'ishares-north-american-techmultimedia-networking-etf','iShares U.S. Digital Infrastructure and Real Estate ETF'),
    'ICLN':(239738,'ishares-global-clean-energy-etf','iShares Global Clean Energy ETF'),
    'POWR':(239653,'ishares-msci-global-energy-producers-etf','iShares U.S. Power Infrastructure ETF'),
})
PAGES={t:f'{ROOT}{pid}/{slug}' for t,(pid,slug,_) in PRODUCTS.items()}
API='https://www.ishares.com/varnish-api/blk-one01-product-data/product-data/api'
FUND_API=API.replace('www.ishares.com','www.blackrock.com')
HOLDINGS_SOURCE='ishares_dated_holdings_api'
META_HISTORY='ishares_historical_xls'
META_LATEST='ishares_dated_facts_api'
AUM_ESTIMATE='ishares_nav_x_shares_estimate'
AUM_OFFICIAL='ishares_key_fund_facts'
META_SOURCES={META_HISTORY,META_LATEST}
NS={'ss':'urn:schemas-microsoft-com:office:spreadsheet'}
SS='{'+NS['ss']+'}'


def common(ticker,component):
    return dict(appType='PRODUCT_PAGE',appSubType='ISHARES',targetSite='us-ishares',
                locale='en_US',portfolioId=PRODUCTS[ticker][0],component=component,userType='individual')


def data_url(ticker,component,target=None):
    return API+'/v2/get-product-data?'+urlencode(common(ticker,component)|dict(
        excludeContent='true',includeConfig='true',asOfDate=target or ''))


def history_url(ticker):
    return FUND_API+'/v1/get-fund-document?'+urlencode(common(ticker,'fundDownload'))


def get(url,ticker,timeout=45):
    # Public endpoint with conservative bounded retries; no browser required.
    last=None
    for attempt in range(3):
        try:
            r=requests.get(url,headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36',
                'Referer':PAGES[ticker],'Accept':'application/json,application/vnd.ms-excel,*/*',
                'x-application-id':'pp-ui-csr'},timeout=(10,timeout))
            if r.status_code==429:
                delay=r.headers.get('Retry-After','')
                time.sleep(min(90,max(8,int(delay) if delay.isdigit() else 8*(attempt+1))))
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last=e
            if attempt<2:time.sleep(2*(attempt+1))
    raise RuntimeError(f'{ticker}: official response failed: {last}')


def number(v):
    try:
        x=float(str(v).replace(',','').replace('$','').strip())
        return x if math.isfinite(x) else None
    except (TypeError,ValueError):
        return None


def key(v):
    return archive.datekey(str(v)) if v is not None else ''


def iso(d):
    return f'{d[:4]}/{d[4:6]}/{d[6:]}'


def clean(v):
    return '' if v is None or str(v).strip() in ('','-','--','N/A','None') else str(v).strip()


def name_match(ticker,name):
    return re.sub(r'[^a-z0-9]','',str(name).lower())==re.sub(r'[^a-z0-9]','',PRODUCTS[ticker][2].lower())


def check_product(j,ticker):
    if str(j.get('productId'))!=str(PRODUCTS[ticker][0]) or not name_match(ticker,j.get('fundName','')):
        raise ValueError(f'{ticker}: official response product mismatch')
    if j.get('currencyCode','USD')!='USD':
        raise ValueError(f'{ticker}: unexpected fund currency')


@lru_cache(maxsize=2048)
def verified_session(d,now):
    return completed_session(d,now)

def ensure_day(d,now,target=None):
    if not d or not verified_session(d,now) or (target and d!=key(target)):
        raise ValueError(f'expected {target or "completed NYSE session"}, received {d or "undated"}')
    return d


def base_meta(ticker,d,nav,shares,source,url,now):
    return dict(etf=ticker,meta_asof=iso(d),fund_name=PRODUCTS[ticker][2],
                nav=nav,shares_outstanding=shares,aum_usd=round(nav*shares,2),
                net_cash_usd=None,meta_source=source,shares_outstanding_source=source,
                aum_source=AUM_ESTIMATE,nav_asof=iso(d),shares_outstanding_asof=iso(d),
                aum_asof=iso(d),source_meta_asof=iso(d),source_url=url,
                fetched_at_taipei=now.astimezone(TZ).strftime('%Y-%m-%d %H:%M:%S'),
                provider='ishares',note='NAV and shares are dated official values; AUM is estimated from NAV × shares, not published net assets.')


def spreadsheet_rows(sheet):
    for r in sheet.xpath('./ss:Table/ss:Row',namespaces=NS):
        row=[]
        for cell in r.xpath('./ss:Cell',namespaces=NS):
            if cell.get(SS+'Index'):
                at=int(cell.get(SS+'Index'))-1
                row.extend(['']*max(0,at-len(row)))
            data=cell.find(SS+'Data')
            row.append(''.join(data.itertext()).strip() if data is not None else '')
        yield row


def parse_history(payload,ticker,now,start=None,end=None):
    """The Historical worksheet has daily NAV and directly published shares."""
    tr=etree.fromstring(payload,etree.XMLParser(recover=True,resolve_entities=False,
                                                no_network=True,huge_tree=True))
    if tr is None or tr.tag!=SS+'Workbook':
        raise ValueError(f'{ticker}: unexpected fundDownload workbook')
    sh=tr.xpath('//ss:Worksheet[@ss:Name="Historical"]',namespaces=NS)
    hold=tr.xpath('//ss:Worksheet[@ss:Name="Holdings"]',namespaces=NS)
    if len(sh)!=1 or len(hold)!=1:raise ValueError(f'{ticker}: missing required official worksheet')
    hp=list(spreadsheet_rows(hold[0]))[:5]
    if not any(r and name_match(ticker,r[0]) for r in hp):
        raise ValueError(f'{ticker}: workbook identity mismatch')
    gen=spreadsheet_rows(sh[0]);header=next(gen,[])
    cols={str(v).strip().lower():i for i,v in enumerate(header)}
    required=('as of','nav per share','shares outstanding')
    if not all(x in cols for x in required):raise ValueError(f'{ticker}: missing historical shares/NAV fields')
    out={};conflicts=set()
    for r in gen:
        if len(r)<=max(cols[x] for x in required):continue
        d=key(r[cols['as of']])
        if not d or (start and d<key(start)) or (end and d>key(end)):continue
        if not verified_session(d,now):continue
        nav=number(r[cols['nav per share']]);shares=number(r[cols['shares outstanding']])
        if nav is None or shares is None or nav<=0 or shares<=0:continue
        if d in out and (nav,shares)!=(out[d]['nav'],out[d]['shares_outstanding']):
            conflicts.add(d);continue
        out[d]=base_meta(ticker,d,nav,shares,META_HISTORY,history_url(ticker),now)
        out[d]['source_xls_sha256']=sha256(payload).hexdigest()
    if conflicts:raise ValueError(f'{ticker}: conflicting history rows: {sorted(conflicts)}')
    return pd.DataFrame([out[d] for d in sorted(out)])


def points(j,component,container):
    return j.get('componentsByNameMap',{}).get(component,{}).get(
        'containersByNameMap',{}).get(container,{}).get('dataPointsByNameMap',{})


def parse_latest_meta(facts,header,ticker,now):
    check_product(facts,ticker);check_product(header,ticker)
    f=points(facts,'keyFundFacts','default');h=points(header,'fundHeader','fundNav')
    n=h.get('navAmount',{});s=f.get('sharesOutstanding',{});a=f.get('totalNetAssetsFundLevel',{})
    dates={key(x.get('asOfDate')) for x in (n,s,a)}
    if len(dates)!=1:raise ValueError(f'{ticker}: NAV/shares/AUM have different dates {dates}')
    d=ensure_day(next(iter(dates)),now)
    nav,shares,aum=[number(x.get('value')) for x in (n,s,a)]
    if any(x is None or x<=0 for x in (nav,shares,aum)):raise ValueError(f'{ticker}: missing official meta values')
    row=base_meta(ticker,d,nav,shares,META_LATEST,data_url(ticker,'keyFundFacts'),now)
    row.update(aum_usd=aum,aum_source=AUM_OFFICIAL,nav_source_url=data_url(ticker,'fundHeader'),
               cusip=clean(f.get('cusip',{}).get('value')),note='Official NAV, shares outstanding and net assets have the same verified date.')
    return pd.DataFrame([row])


def parse_holdings(j,ticker,now,target=None,source_url=None,digest=''):
    """All-holdings endpoint supplies actual date, full quantities and IDs."""
    check_product(j,ticker)
    cloud=points(j,'holdings','all')
    d=ensure_day(key(cloud.get('asOfDate',{}).get('value')),now,target)
    fields={'ticker':'ticker','name':'issueName','shares_held':'unitsHeld','weight_pct':'holdingPercent',
            'market_value_usd':'marketValue','cusip':'cusip','isin':'isin','sedol':'sedol',
            'sector':'sectorName','asset_class':'assetClass','country':'countryOfRisk','currency':'currencyCode',
            'exchange':'exchange','price':'unitPrice'}
    core=['ticker','name','shares_held','weight_pct','market_value_usd']
    vals={k:cloud.get(v,{}).get('value') for k,v in fields.items()}
    n=len(vals['ticker']) if isinstance(vals['ticker'],list) else 0
    if n<10 or any(not isinstance(vals[k],list) or len(vals[k])!=n for k in core):
        raise ValueError(f'{ticker} {d}: incomplete all-holdings arrays')
    for k,v in list(vals.items()):
        if not isinstance(v,list) or len(v)!=n:
            if v is not None:raise ValueError(f'{ticker} {d}: inconsistent array {k}')
            vals[k]=['']*n
    frame=pd.DataFrame(vals)
    for k in ('shares_held','weight_pct','market_value_usd','price'):
        frame[k]=frame[k].map(number)
    if frame[['shares_held','weight_pct','market_value_usd']].isna().any().any() or not 98<=frame.weight_pct.sum()<=102:
        raise ValueError(f'{ticker} {d}: missing quantities or incomplete total weight ({frame.weight_pct.sum()})')
    for k in ('ticker','name','cusip','isin','sedol','sector','asset_class','country','currency','exchange'):
        frame[k]=frame[k].map(clean)
    frame['ticker']=frame.ticker.str.upper()
    if (~(frame['ticker'].ne('')|frame['name'].ne('')|frame['isin'].ne('')|frame['cusip'].ne(''))).any():
        raise ValueError(f'{ticker} {d}: unidentified security')
    frame.insert(0,'etf',ticker);frame.insert(1,'holding_asof',iso(d))
    frame['holding_source']=HOLDINGS_SOURCE;frame['source_url']=source_url or data_url(ticker,'holdings.all',target)
    frame['source_holding_asof']=iso(d);frame['source_file_sha256']=digest
    frame['fetched_at_taipei']=now.astimezone(TZ).strftime('%Y-%m-%d %H:%M:%S')
    frame['industry']='';frame['raw_columns']='official holdings.all data points'
    return frame


def fetch_holdings(ticker,target=None,now=None):
    now=now or datetime.now(TZ);url=data_url(ticker,'holdings.all',key(target) if target else None)
    r=get(url,ticker)
    return parse_holdings(r.json(),ticker,now,target,url,sha256(r.content).hexdigest())


def fetch_meta(ticker,target=None,now=None):
    now=now or datetime.now(TZ)
    if not target:
        try:
            facts=get(data_url(ticker,'keyFundFacts'),ticker).json()
            header=get(data_url(ticker,'fundHeader'),ticker).json()
            return parse_latest_meta(facts,header,ticker,now)
        except Exception as e:
            print(f'{ticker}: same-date facts unavailable, using Historical workbook: {str(e)[:150]}')
    r=get(history_url(ticker),ticker)
    # Only parse recent month or the exact requested day, not 25 years on every run.
    if target:start=end=key(target)
    else:
        end=now.astimezone(ZoneInfo('America/New_York')).strftime('%Y%m%d')
        start=(pd.Timestamp(end)-pd.Timedelta(days=35)).strftime('%Y%m%d')
    df=parse_history(r.content,ticker,now,start,end)
    if df.empty:raise ValueError(f'{ticker}: no verified Historical date {target or "recent"}')
    return df.tail(1)
