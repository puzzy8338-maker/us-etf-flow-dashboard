"""Tema's current Fund Snapshot and independently dated holdings downloads."""
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import re
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
import pandas as pd
from openpyxl import load_workbook

TICKERS = frozenset(('DISK', 'LAZR', 'NASA', 'VOLT'))
TZ = ZoneInfo('Asia/Taipei')
BASE = 'https://temaetfs.com/'
CSV_FIELDS = ('holdings_date', 'ticker', 'cusip', 'proper_name', 'shares',
              'market_value', 'percent_of_nav', 'is_cash', 'country', 'sector')
XLSX_FIELDS = ('% of Net Assets', 'Name', 'Identifier', 'CUSIP', 'Shares Held', 'Market Value')


def page_url(ticker):
    if ticker not in TICKERS:
        raise ValueError(f'Unsupported Tema ETF: {ticker}')
    return BASE + ticker.lower()


def date_key(value):
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y%m%d')
    value = str(value or '').strip()
    value = re.sub(r'^As of\s+', '', value, flags=re.I).replace(',', '')
    for fmt in ('%Y%m%d', '%Y-%m-%d', '%Y/%m/%d', '%m/%d/%Y', '%b %d %Y', '%B %d %Y'):
        try:
            return datetime.strptime(value, fmt).strftime('%Y%m%d')
        except ValueError:
            pass
    return ''


def iso(key):
    return f'{key[:4]}/{key[4:6]}/{key[6:]}'


def clean(value):
    return '' if value is None else str(value).strip()


def decimal(value, required=True):
    s = clean(value).replace('$', '').replace(',', '')
    if not s and not required:
        return None
    try:
        d = Decimal(s)
    except InvalidOperation:
        raise ValueError(f'Invalid official number: {value!r}')
    if not d.is_finite():
        raise ValueError(f'Non-finite official number: {value!r}')
    return d


def stamp(now=None):
    return (now or datetime.now(TZ)).astimezone(TZ).strftime('%Y-%m-%d %H:%M:%S')


def load_page(ticker, http_get):
    response = http_get(page_url(ticker), timeout=30, retries=3)
    return BeautifulSoup(response.text, 'html.parser')


def parse_meta(soup, ticker, now=None):
    """Use only the independently dated Fund Snapshot, not performance data."""
    section = soup.select_one('#fund-details')
    if not section:
        raise ValueError('Fund Snapshot section missing')
    heading = section.select_one('.section-head h2')
    pill = section.select_one('.section-head .pill')
    if not heading or heading.get_text(' ', strip=True) != 'Fund Snapshot' or not pill:
        raise ValueError('Unrecognized Fund Snapshot section')
    day = date_key(pill.get_text(' ', strip=True))
    if not day:
        raise ValueError('Fund Snapshot as-of date missing')
    fields = {}
    for row in section.select('.kv-row'):
        label = row.select_one('.kv-row__label')
        value = row.select_one('.kv-row__value')
        if label and value:
            k = label.get_text(' ', strip=True)
            v = value.get_text(' ', strip=True)
            if k in fields and fields[k] != v:
                raise ValueError(f'Conflicting Fund Snapshot field {k}')
            fields[k] = v
    if fields.get('Ticker', '').upper() != ticker:
        raise ValueError('Fund Snapshot ticker mismatch')
    nav = decimal(fields.get('NAV'))
    aum = decimal(fields.get('AUM'))
    shares = decimal(fields.get('Shares Outstanding'))
    if min(nav, aum, shares) <= 0 or shares != shares.to_integral_value():
        raise ValueError('Incomplete or invalid Fund Snapshot metrics')
    name = soup.find('h1')
    return pd.DataFrame([dict(etf=ticker, meta_asof=iso(day),
         fund_name=name.get_text(' ', strip=True) if name else ticker,
         nav=float(nav), shares_outstanding=int(shares), aum_usd=float(aum), net_cash_usd=None,
         meta_source='tema_fund_snapshot', shares_outstanding_source='tema_fund_snapshot',
         source_url=page_url(ticker), fetched_at_taipei=stamp(now), provider='tema',
         cusip=fields.get('CUSIP',''), inception_date=fields.get('Inception Date',''),
         expense_ratio=fields.get('Total Expense Ratio',''), primary_exchange=fields.get('Primary Exchange',''),
         note='Official dated Fund Snapshot; shares explicitly published, not inferred.')])


def holdings_manifest(soup, ticker):
    """Require the new holdings block, its full count, and matching dated links."""
    section = soup.select_one('#holdings[data-as-of]')
    if not section:
        raise ValueError('New Tema holdings section missing')
    day = date_key(section.get('data-as-of'))
    pill = section.select_one('[data-holdings-pill]')
    match = re.search(r'\bof\s+(\d+)\s*·\s*(As of .+)$',
                      pill.get_text(' ', strip=True) if pill else '', re.I)
    try:
        count = int(section.get('data-count', ''))
    except ValueError:
        raise ValueError('Missing full holdings count')
    if not day or not match or date_key(match[2]) != day or int(match[1]) != count or count < 1:
        raise ValueError('Holdings section as-of/count inconsistent')
    links = {}
    for a in section.select('a[href]'):
        url = urljoin(page_url(ticker), a['href'])
        parts = urlparse(url)
        if parts.scheme != 'https' or parts.hostname not in ('temaetfs.com', 'www.temaetfs.com'):
            continue
        m = re.fullmatch(r'/hubfs/fund-data/holdings/'+re.escape(ticker)+r'-holdings-(\d{8})\.(csv|xlsx)',
                         parts.path, re.I)
        if not m:
            continue
        try:
            link_day = datetime.strptime(m[1], '%m%d%Y').strftime('%Y%m%d')
        except ValueError:
            continue
        if link_day != day:
            continue
        kind = m[2].lower()
        if kind in links and links[kind] != url:
            raise ValueError(f'Conflicting {kind} holdings download links')
        links[kind] = url
    if not links:
        raise ValueError('No date-matched official holdings link')
    return day, count, links


def read_csv(payload, day):
    reader = csv.DictReader(StringIO(payload.decode('utf-8-sig')))
    if not reader.fieldnames or set(CSV_FIELDS) - set(reader.fieldnames):
        raise ValueError('Unexpected Tema dated CSV columns')
    rows = list(reader)
    for r in rows:
        if None in r or date_key(r.get('holdings_date')) != day:
            raise ValueError('CSV row date does not match holdings page/link')
        if r.get('is_cash') not in ('0', '1'):
            raise ValueError('Invalid CSV cash flag')
    return rows, ' | '.join(reader.fieldnames)


def read_xlsx(payload, ticker, day):
    wb = load_workbook(BytesIO(payload), read_only=True, data_only=True)
    try:
        if ticker not in wb.sheetnames:
            raise ValueError('XLSX worksheet ticker mismatch')
        it = wb[ticker].iter_rows(values_only=True)
        if clean(next(it)[0]).upper() != ticker or date_key(next(it)[0]) != day:
            raise ValueError('XLSX ticker/date does not match holdings page/link')
        header = tuple(clean(v) for v in next(it))
        if header != XLSX_FIELDS:
            raise ValueError('Unexpected Tema dated XLSX columns')
        out = []
        for raw in it:
            if not any(clean(v) for v in raw):
                continue
            weight,name,symbol,cusip,shares,market = raw
            out.append(dict(proper_name=name,ticker=symbol,cusip=cusip,shares=shares,
                market_value=market,percent_of_nav=weight,is_cash='1' if 'CASH' in clean(name).upper() and not clean(symbol) else '0',
                country='',sector=''))
        return out, ' | '.join(header)
    finally:
        wb.close()


def parse_holdings(payload, ticker, day, count, url, kind, now=None):
    raw, headers = read_csv(payload, day) if kind == 'csv' else read_xlsx(payload, ticker, day)
    if len(raw) != count:
        raise ValueError(f'Holdings file count {len(raw)} does not match official full count {count}')
    total = Decimal(0)
    out = []
    checksum = sha256(payload).hexdigest()
    for r in raw:
        symbol, name, cusip = clean(r.get('ticker')).upper(), clean(r.get('proper_name')), clean(r.get('cusip'))
        if not name:
            raise ValueError('Missing holding identity')
        cash = r['is_cash'] == '1'
        shares = decimal(r.get('shares'), required=not cash)
        value = decimal(r.get('market_value'))
        weight = decimal(r.get('percent_of_nav')) * 100
        total += weight
        out.append(dict(etf=ticker, holding_asof=iso(day),ticker=symbol,name=name,
             shares_held=float(shares) if shares is not None else None,weight_pct=float(weight),
             market_value_usd=float(value),cusip=cusip,isin='',sedol='',sector=clean(r.get('sector')),
             industry='',asset_class='',country=clean(r.get('country')),currency='',
             source_url=url,holding_source='tema_dated_holdings_'+kind,
             source_page_asof=iso(day),source_page_url=page_url(ticker),
             source_file_sha256=checksum,raw_columns=headers,fetched_at_taipei=stamp(now)))
    if not Decimal('95') <= total <= Decimal('105'):
        raise ValueError(f'Incomplete holdings weight sum: {total}%')
    return pd.DataFrame(out)


def fetch_holdings(soup, ticker, http_get):
    """Prefer the current official CSV, then its independently dated XLSX."""
    day,count,links = holdings_manifest(soup,ticker)
    errors = []
    for kind in ('csv','xlsx'):
        if kind not in links:
            continue
        try:
            payload = http_get(links[kind], timeout=40, retries=2).content
            return parse_holdings(payload,ticker,day,count,links[kind],kind)
        except Exception as e:
            errors.append(f'{kind}: {e}')
    raise RuntimeError('; '.join(errors) or 'No verified full holdings download')
