"""Official State Street Select Sector SPDR NAV History adapter.

NAV, shares and net assets are an indivisible dated row. Daily holdings are
fetched separately by the caller; a fund page never promotes their date.
"""
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
from math import isfinite
import re
from zoneinfo import ZoneInfo

import pandas as pd
from openpyxl import load_workbook

XL_TICKERS = frozenset('XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY'.split())
HISTORY_TICKERS = XL_TICKERS | {'GLD', 'XBI', 'DIA', 'XNTK', 'XSD', 'XSW', 'XITK', 'XOP'}
NAV_SOURCE = 'ssga_nav_history_xlsx'
PAGE_SOURCE = 'ssga_page'
TAIPEI = ZoneInfo('Asia/Taipei')
NY = ZoneInfo('America/New_York')
BASE = 'https://www.ssga.com/library-content/products/fund-data/etfs/us/'
METRICS = ('nav', 'shares_outstanding', 'aum_usd')


def nav_url(ticker):
    if ticker not in HISTORY_TICKERS:
        raise ValueError(f'Not a supported SPDR NAV History fund: {ticker}')
    return BASE + f'navhist-us-en-{ticker.lower()}.xlsx'


def date_key(value):
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y%m%d')
    value = str(value or '').strip().replace(',', '').replace('.', '')
    for fmt in ('%Y%m%d', '%d-%b-%Y', '%d-%B-%Y', '%Y-%m-%d',
                '%Y/%m/%d', '%m/%d/%Y', '%b %d %Y', '%B %d %Y'):
        try:
            return datetime.strptime(value, fmt).strftime('%Y%m%d')
        except ValueError:
            pass
    return ''


def completed_session(key, now):
    """No weekday or previous-session guess for an explicitly dated XL file."""
    import exchange_calendars as xcals

    key = date_key(key)
    if not key or key > now.astimezone(NY).strftime('%Y%m%d'):
        return False
    session = pd.Timestamp(datetime.strptime(key, '%Y%m%d'))
    cal = xcals.get_calendar('XNYS')
    if not cal.first_session <= session <= cal.last_session or not cal.is_session(session):
        return False
    return cal.session_close(session) <= pd.Timestamp(now).tz_convert('UTC')


def iso(key):
    return f'{key[:4]}/{key[4:6]}/{key[6:]}'


def number(value, suffix=''):
    try:
        v = float(str(value).replace(',', '').replace('$', '').strip())
        v *= {'K': 1e3, 'M': 1e6, 'B': 1e9, '': 1}[suffix.upper()]
        return v if isfinite(v) else None
    except (ValueError, TypeError, KeyError):
        return None


def base_row(ticker, key, name, source, url, now):
    return dict(etf=ticker, meta_asof=iso(key), fund_name=name,
                nav=None, shares_outstanding=None, aum_usd=None,
                net_cash_usd=None, meta_source=source,
                shares_outstanding_source=source, source_url=url,
                fetched_at_taipei=now.astimezone(TAIPEI).isoformat(timespec='seconds'),
                note='')


def parse_nav_history_rows(payload, ticker, now, target=None, start=None, end=None, latest_only=False):
    """Validate issuer ticker and header, select latest completed or exact date."""
    url = nav_url(ticker)
    wb = load_workbook(BytesIO(payload), read_only=True, data_only=True)
    try:
        sheet = next((s for s in wb if s.title.strip().lower() == 'navhist'), None)
        if sheet is None:
            raise ValueError('Missing official navhist worksheet')
        ticker_in_file, name, cols = '', '', None
        records, conflicts = {}, set()
        required = ('date', 'nav', 'shares outstanding', 'total net assets')
        for raw in sheet.iter_rows(values_only=True):
            if cols is None:
                cells = [str(v or '').strip().lower() for v in raw]
                if cells and cells[0].rstrip(':') == 'ticker symbol':
                    ticker_in_file = str(raw[1] or '').strip().upper().removesuffix('®').strip()
                if cells and cells[0].rstrip(':') == 'fund name':
                    name = str(raw[1] or '').strip()
                if all(cells.count(h) == 1 for h in required):
                    cols = [cells.index(h) for h in required]
                continue
            d = date_key(raw[cols[0]])
            if not d or (target and d != date_key(target)) or (start and d < date_key(start)) or (end and d > date_key(end)):
                continue
            values = tuple(number(raw[i]) for i in cols[1:])
            if any(v is None or v <= 0 for v in values):
                continue
            nav, shares, aum = values
            # NAV is rounded by the issuer; accept only a consistent full row.
            if abs(nav * shares - aum) > max(1, aum * 1e-5):
                continue
            if d in records and records[d] != values:
                conflicts.add(d)
            records[d] = values
        if ticker_in_file != ticker or cols is None:
            raise ValueError(f'NAV History identity/header mismatch: {ticker_in_file!r}')
        result=[]
        digest=sha256(payload).hexdigest()
        for d in sorted(records, reverse=True):
            if d in conflicts:
                continue
            if completed_session(d, now):
                row = base_row(ticker, d, name, NAV_SOURCE, url, now)
                row.update(zip(METRICS, records[d]))
                row['source_xlsx_sha256'] = digest
                row['note'] = 'Official dated NAV History row; no inferred shares.'
                result.append(row)
                if latest_only:break
        if result:return result
        raise ValueError(f'No complete verified NAV History row for {target or "latest"}')
    finally:
        wb.close()


def parse_nav_history(payload, ticker, now, target=None):
    return parse_nav_history_rows(payload,ticker,now,target=target,latest_only=True)[0]


# Official page is a lower-priority fallback, and the cash label has its own
# date. Never glue a newer/stale page metric onto an older workbook date.
DATE_PATTERN = r'([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})'
VALUE = r'([+-]?[0-9,.]+)\s*([KMB]?)'


def parse_page(html, ticker, url, now):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, 'html.parser')
    text = re.sub(r'\s+', ' ', soup.get_text(' '))
    h1 = soup.find('h1')
    name = h1.get_text(' ', strip=True) if h1 else ''
    meta = re.search(r'Fund Net Asset Value as of\s+' + DATE_PATTERN
                     + r'\s+(.*?)(?:Most Recent NAV|Morningstar Rating|Fund Performance|Top Holdings|$)',
                     text, flags=re.I)
    row = None
    if meta:
        d = date_key(meta[1])
        sec = meta[2]
        if completed_session(d, now):
            row = base_row(ticker, d, name, PAGE_SOURCE, url, now)
            patterns = (r'\bNAV\b.*?\$\s*' + VALUE,
                        r'\bShares Outstanding\s+' + VALUE,
                        r'\bAssets Under Management\s+\$?\s*' + VALUE)
            for key, pattern in zip(METRICS, patterns):
                match = re.search(pattern, sec, flags=re.I)
                if match:
                    row[key] = number(match[1], match[2])
            if any(row[k] is None or row[k] <= 0 for k in METRICS):
                row = None
    cash = re.search(r'Fund Net Cash Amount as of\s+' + DATE_PATTERN
                     + r'\s+Net Cash Amount\s+\$?\s*' + VALUE, text, flags=re.I)
    cash_fields = {}
    if cash:
        d = date_key(cash[1])
        amount = number(cash[2], cash[3])
        if amount is not None and completed_session(d, now):
            cash_fields = dict(net_cash_usd=amount, net_cash_asof=iso(d),
                               net_cash_source_url=url)
    return row, cash_fields


def fetch_meta(ticker, http_get, page_url, target=None, now=None):
    """NAV History first; page only for same-date net cash / documented fallback."""
    now = now or datetime.now(TAIPEI)
    row = None
    history_error = ''
    try:
        r = http_get(nav_url(ticker), timeout=30, retries=3)
        row = parse_nav_history(r.content, ticker, now, target=target)
    except Exception as e:
        history_error = str(e)

    page, cash, page_error = None, {}, ''
    if page_url:
        try:
            r = http_get(page_url, timeout=30, retries=2)
            page, cash = parse_page(r.text, ticker, page_url, now)
        except Exception as e:
            page_error = str(e)
    if row is None:
        if page is None or (target and date_key(page['meta_asof']) != date_key(target)):
            raise RuntimeError(f'{ticker} NAV History unavailable ({history_error}); '
                               f'no matching verified fund page ({page_error})')
        row = page
        row['note'] = f'Lower-priority dated official fund page (rounded); NAV History: {history_error}'
    if cash and cash['net_cash_asof'] == row['meta_asof']:
        row.update(cash)
    else:
        row['note'] += ' No independently verified same-date net cash.'
    return pd.DataFrame([row])
