"""Issuer-verified GLD, XBI, BOTZ and PPA data.

GLD quantity is physical gold in troy ounces, NOT shares of a security.
All holding dates and financial dates are independent; never backdate current data.
"""
from datetime import datetime
from io import BytesIO, StringIO
import csv, json, re
from hashlib import sha256
from zoneinfo import ZoneInfo
import pandas as pd
from openpyxl import load_workbook
import archive
import ssga_xl as ss
import cybersecurity as cy

TZ=ZoneInfo('Asia/Taipei')
TICKERS=frozenset(('GLD','XBI','BOTZ','PPA'))
PAGE={
 'GLD':'https://www.ssga.com/us/en/intermediary/etfs/spdr-gold-shares-gld',
 'XBI':'https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-biotech-etf-xbi',
 'BOTZ':'https://www.globalxetfs.com/funds/botz',
 'PPA':'https://www.invesco.com/us/en/financial-products/etfs/invesco-aerospace-defense-etf.html'}
NAME={'GLD':'SPDR Gold Shares','XBI':'State Street SPDR S&P Biotech ETF',
      'BOTZ':'Global X Robotics & Artificial Intelligence ETF','PPA':'Invesco Aerospace & Defense ETF'}
PROVIDER={'GLD':'ssga','XBI':'ssga','BOTZ':'globalx','PPA':'invesco'}
GLD_ARCHIVE='https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en'
XBI_HOLD=ss.BASE+'holdings-daily-us-en-xbi.xlsx'
BOTZ_BR='https://globalxetfs.com.br/en/funds/botz/'
BOTZ_CSV='https://assets.globalxetfs.com/funds/holdings/botz_full-holdings_{date}.csv'
PPA_BASE='https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46137V100'
PPA_HOLD=PPA_BASE+'/holdings/fund?idType=cusip&productType=ETF'
PPA_PRICE=PPA_BASE+'/prices?idType=cusip&variationType=priceListing&productType=ETF&productSubType=ETF'
PPA_NAV=PPA_BASE+'/navs?idType=cusip&productType=ETF&inceptionDate=2005-10-26'

def nowvalue(now=None):return now or datetime.now(TZ)
def verified(value,now=None):
 d=ss.date_key(value)
 if not d or not ss.completed_session(d,nowvalue(now)):
  raise ValueError(f'Not an explicitly dated completed NYSE session: {value!r}')
 return d

def targets(d,target):
 if target and d!=ss.date_key(target):raise ValueError(f'Expected {target}, issuer returned {d}')
 return d

def recent_sessions(now=None,n=4):
 today=nowvalue(now).astimezone(ss.NY).date()
 return [x.strftime('%Y%m%d') for x in pd.date_range(pd.Timestamp(today)-pd.Timedelta(days=14),today)
         if ss.completed_session(x.strftime('%Y%m%d'),nowvalue(now))][-n:]

def get(getter,url):return getter(url,timeout=35,retries=2)
def stamp(now=None):return nowvalue(now).astimezone(TZ).isoformat(timespec='seconds')

def meta(t,d,source,url,nav=None,shares=None,aum=None,now=None,note='',**kw):
 d=verified(d,now); nav,aum,shares=map(cy.number,(nav,aum,shares))
 if any(x is not None and x<=0 for x in (nav,aum,shares)) or (shares is not None and not shares.is_integer()):raise ValueError('Invalid fund metrics')
 if all(x is None for x in (nav,aum,shares)):raise ValueError('Missing fund metrics')
 row=dict(etf=t,meta_asof=ss.iso(d),fund_name=NAME[t],nav=nav,shares_outstanding=shares,aum_usd=aum,
          net_cash_usd=None,meta_source=source,shares_outstanding_source=source if shares is not None else '',
          source_url=url,provider=PROVIDER[t],fetched_at_taipei=stamp(now),note=note)
 row.update(kw);return pd.DataFrame([row])

def holding(t,d,source,url,now=None,**kw):
 d=verified(d,now)
 row=cy.holding(t,datetime.strptime(d,'%Y%m%d').date(),source,url,**kw)
 row['fetched_at_taipei']=stamp(now);return row

def parse_gld_gold(payload,now=None,start=None,end=None):
 """Read aggregate ounces only, never gold-price index or daily bar list."""
 wb=load_workbook(BytesIO(payload),read_only=True,data_only=True)
 try:
  sh=wb['US GLD Historical Archive'];it=sh.iter_rows(values_only=True);header=list(next(it))
  col=header.index('Total Ounces of Gold in the Trust');dc=header.index('Date');out=[]
  for r in it:
   d=ss.date_key(r[dc])
   if not d or (start and d<start) or (end and d>end):continue
   q=cy.number(r[col])
   if q is None or q<=0 or not ss.completed_session(d,nowvalue(now)):continue
   out.append(holding('GLD',d,'spdr_gold_trust_aggregate_ounces',GLD_ARCHIVE,now,
       ticker='GLD:PHYSICAL_GOLD',name='Physical gold (troy oz; not shares)',shares_held=q,
       asset_class='Physical commodity',holding_quantity_unit='troy_oz',source_file_sha256=sha256(payload).hexdigest(),
       note='Trust aggregate ounces; no security shares, market value or weight inferred.'))
  if not out:raise ValueError('No completed dated gold ounces')
  if len({r['holding_asof'] for r in out})!=len(out):raise ValueError('Duplicate gold dates')
  return pd.DataFrame(out)
 finally:wb.close()

def parse_xbi(payload,now=None,target=None):
 wb=load_workbook(BytesIO(payload),read_only=True,data_only=True)
 try:
  s=wb['holdings'];it=s.iter_rows(values_only=True);fund=next(it);identity=next(it);dr=next(it)
  if str(identity[0]).rstrip(':').strip().lower()!='ticker symbol' or str(identity[1]).strip()!='XBI':raise ValueError('XBI identity mismatch')
  if str(dr[0]).rstrip(':').strip().lower()!='holdings':raise ValueError('Missing XBI holdings date')
  d=targets(verified(re.sub(r'^As of\s+','',str(dr[1]),flags=re.I),now),target)
  fields=['Name','Ticker','Identifier','SEDOL','Weight','Sector','Shares Held','Local Currency'];out=[]
  for row in it:
   if list(row[:len(fields)])==fields:break
  else:raise ValueError('XBI header missing')
  for row in it:
   name,tick,cusip,sedol,weight,sector,qty,currency=row[:8]
   if not name or cy.number(weight) is None or cy.number(qty) is None:continue
   out.append(holding('XBI',d,'ssga_holdings_daily_xlsx',XBI_HOLD,now,ticker=tick,name=name,
      cusip=cy.text(cusip),sedol=cy.text(sedol),shares_held=qty,weight_pct=weight,sector=cy.text(sector),
      currency=cy.text(currency),source_file_sha256=sha256(payload).hexdigest()))
  if len(out)<50 or not 98<=sum(r['weight_pct'] for r in out)<=102:raise ValueError('Not a complete XBI holdings file')
  return pd.DataFrame(out)
 finally:wb.close()

def parse_botz_csv(payload,target=None,now=None):
 rows=list(csv.reader(StringIO(payload.decode('utf-8-sig'))))
 if not rows or not rows[0] or rows[0][0].strip()!=NAME['BOTZ']:raise ValueError('BOTZ CSV identity mismatch')
 d=targets(verified(cy.match_date(r'Fund Holdings Data as of',rows[1][0],nowvalue(now).astimezone(ss.NY).date()),now),target)
 url=BOTZ_CSV.format(date=d);out=[]
 if [cy.key(x) for x in rows[2]]!=['ofnetassets','ticker','name','sedol','marketprice','sharesheld','marketvalue']:raise ValueError('BOTZ CSV header mismatch')
 for r in rows[3:]:
  if len(r)!=7:continue
  w,t,n,sedol,_,q,mv=r
  if not n:continue
  out.append(holding('BOTZ',d,'globalx_official_full_csv',url,now,ticker=t,name=n,sedol=sedol,
       shares_held=q,weight_pct=w,market_value_usd=mv,source_file_sha256=sha256(payload).hexdigest()))
 return cy.validate_holdings(out,minimum=40)

def parse_botz_us(s,now=None):
 txt=cy.visible(cy.document(s));m=re.search(r'Fund Details\s+As of\s*('+cy.DATE+r')(.*?)(?:ETF Prices|$)',txt,re.I)
 if not m or not re.search(r'Ticker\s+BOTZ\b',m[2],re.I):raise ValueError('BOTZ dated US details unavailable')
 d=verified(m[1],now);details=m[2]
 assets=cy.numeric_label(details,'Net Assets');shares=cy.numeric_label(details,'Shares Outstanding')
 q=re.search(r'ETF Prices\s+As of\s*('+cy.DATE+r')(.*?)(?:Holdings|Distributions|Portfolio Analytics|$)',txt,re.I)
 nav=cy.numeric_label(q[2],'NAV') if q and ss.date_key(q[1])==d else None
 if not shares:raise ValueError('BOTZ US Shares Outstanding missing')
 return meta('BOTZ',d,'globalx_us_fund_page',PAGE['BOTZ'],nav,shares,assets,now,note='Official shares; displayed NAV/AUM rounded.')

def parse_botz_br(s,now=None):
 doc=cy.document(s);table,kv=cy.pair_table(doc,['Net Assets','NAV','Inception Date'])
 d=verified(cy.match_date(r'Key Information\s+As of',cy.visible(table.getparent()),nowvalue(now).astimezone(ss.NY).date()),now)
 _,ids=cy.pair_table(doc,['Ticker','Number of Holdings'])
 if ids.get('ticker')!='BOTZ':raise ValueError('BOTZ regional identity mismatch')
 return meta('BOTZ',d,'globalx_br_fund_page',BOTZ_BR,kv['nav'],None,kv['netassets'],now,
    note='Official regional NAV and rounded AUM; shares unavailable, not inferred.')

def parse_ppa_price(o,now=None,target=None):
 if o.get('cusip')!='46137V100' or o.get('currency')!='USD':raise ValueError('PPA identity/currency mismatch')
 d=targets(verified(o.get('effectiveDate'),now),target)
 return meta('PPA',d,'invesco_official_prices_api',PPA_PRICE,o['nav'],o['sharesOutstanding'],o['marketValue'],now,cusip=o['cusip'],
      note='Official effective-date price, exact shares and total net assets.')

def parse_ppa_nav(o,now=None,start=None,end=None):
 if o.get('cusip')!='46137V100' or o.get('currency')!='USD':raise ValueError('PPA NAV identity mismatch')
 chart=[x for x in o['lineChartData'] if x.get('type')=='NAV']
 if len(chart)!=1:raise ValueError('PPA NAV series mismatch')
 out=[]
 for row in chart[0]['data']:
  d=ss.date_key(row.get('date'))
  if not d or (start and d<start) or (end and d>end) or not ss.completed_session(d,nowvalue(now)):continue
  out.append(meta('PPA',d,'invesco_official_nav_history',PPA_NAV,row['value'],now=now,note='Historical NAV only; official same-day shares/AUM unavailable, not inferred.'))
 if not out:raise ValueError('No verified PPA NAV dates')
 return pd.concat(out,ignore_index=True)

def parse_ppa_hold(o,now=None,target=None):
 if o.get('cusip')!='46137V100':raise ValueError('PPA holdings identity mismatch')
 # effectiveDate may be following publication/calendar day. Only effectiveBusinessDate is the portfolio date.
 d=targets(verified(o.get('effectiveBusinessDate'),now),target)
 rs=o.get('holdings',[])
 if len(rs)!=o.get('totalNumberOfHoldings') or len(rs)<40:raise ValueError('PPA incomplete holdings')
 out=[holding('PPA',d,'invesco_official_holdings_api',PPA_HOLD,now,ticker=r.get('ticker'),name=r.get('issuerName'),
        shares_held=r.get('units'),weight_pct=r.get('percentageOfTotalNetAssets'),market_value_usd=r.get('marketValueBase'),
        cusip=cy.text(r.get('cusip')),currency=cy.text(r.get('currency')),asset_class=cy.text(r.get('securityTypeName')))
      for r in rs]
 if any(not r['name'] or r['shares_held'] is None or r['market_value_usd'] is None for r in out):raise ValueError('PPA incomplete holding values')
 if not 98<=sum(r['weight_pct'] for r in out if r['weight_pct'] is not None)<=102:raise ValueError('PPA weights incomplete')
 return pd.DataFrame(out)

def fetch_meta(ticker,getter,target=None,now=None):
 if ticker in ('GLD','XBI'):
  return ss.fetch_meta(ticker,getter,PAGE[ticker],target=target,now=now)
 if ticker=='BOTZ':
  errors=[]
  for url,parse in [(PAGE[ticker],parse_botz_us),(BOTZ_BR,parse_botz_br)]:
   try:
    df=parse(get(getter,url).text,now);targets(ss.date_key(df.meta_asof.iloc[0]),target);return df
   except Exception as e:errors.append(str(e))
  raise ValueError('; '.join(errors))
 if ticker=='PPA':
  try:return parse_ppa_price(get(getter,PPA_PRICE).json(),now,target)
  except Exception:
   if not target:raise
   return parse_ppa_nav(get(getter,PPA_NAV).json(),now,target,target)
 raise ValueError(ticker)

def fetch_holdings(ticker,getter,target=None,now=None):
 if ticker=='GLD':
  recent=recent_sessions(now,7);df=parse_gld_gold(get(getter,GLD_ARCHIVE).content,now,target or recent[0],target or recent[-1])
  return df[df.holding_asof==df.holding_asof.max()]
 if ticker=='XBI':return parse_xbi(get(getter,XBI_HOLD).content,now,target)
 if ticker=='PPA':return parse_ppa_hold(get(getter,PPA_HOLD).json(),now,target)
 if ticker=='BOTZ':
  errors=[]
  for d in ([target] if target else reversed(recent_sessions(now,3))):
   try:return parse_botz_csv(get(getter,BOTZ_CSV.format(date=d)).content,d,now)
   except Exception as e:errors.append(str(e))
  raise ValueError('; '.join(errors))
 raise ValueError(ticker)
