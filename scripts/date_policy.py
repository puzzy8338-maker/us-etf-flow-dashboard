"""Map clearly premature or wrong-year source dates to a completed NYSE session.

The source dates are retained. A mapped as-of is a user-authorized effective
snapshot date, not a claim that the issuer explicitly labelled it that way.
"""
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo
import archive

TAIPEI=ZoneInfo('Asia/Taipei')
NY=ZoneInfo('America/New_York')
TEMA={'DISK','LAZR','VOLT','NASA'}


def captured_at(value):
    try:
        t=datetime.fromisoformat(str(value).strip().replace('Z','+00:00'))
        return t.replace(tzinfo=TAIPEI) if t.tzinfo is None else t
    except (TypeError,ValueError):
        return None


@lru_cache(maxsize=512)
def sessions_at(capture_minute):
    """Previous completed and next not-yet-completed NYSE trading session.
    
    The calendar respects exchange holidays and early closes; no weekday-only
    fallback is used if a calendar is unavailable.
    """
    import exchange_calendars as xcals
    import pandas as pd
    stamp=pd.Timestamp(capture_minute).tz_convert('UTC')
    day=stamp.tz_convert('America/New_York').date()
    cal=xcals.get_calendar('XNYS')
    sessions=cal.sessions_in_range(pd.Timestamp(day-timedelta(days=16)),pd.Timestamp(day+timedelta(days=16)))
    prior=[];next_day=None
    for session in sessions:
        key=session.strftime('%Y%m%d')
        if cal.session_close(session)<=stamp:
            prior.append(key)
        elif next_day is None:
            next_day=key
    return (prior[-1] if prior else None,next_day,tuple(prior[-3:]))


def session_info(t):
    # Minute rounding is safe for regular exchange close instants.
    return sessions_at(t.replace(second=0,microsecond=0))


def effective_date(reported, capture, ticker='', sessions=None):
    """Return (effective date, reason); do not invent an unrelated date."""
    key=archive.datekey(reported)
    if not key or not capture:
        return key,''
    if sessions is None:
        sessions=session_info(capture)
    prior,upcoming,recent=sessions
    if not prior:return key,''
    # Source gives the immediate trading session whose close is still ahead.
    # This commonly occurs for holdings posted before the next trading day.
    if key==upcoming:
        return prior,'next_session_before_close'
    # One-year label error. Preserve month/day, require a real recent
    # completed session; generalized to the immediately previous session.
    try:
        corrected=str(int(key[:4])-1)+key[4:]
    except (ValueError,TypeError):
        return key,''
    if corrected==prior or (ticker in TEMA and corrected in recent):
        return corrected,'source_year_typo'
    return key,''


def adjusted_records(data,kind,tema_page_dates=None,allow_override=False,sessions=None):
    """Return rows with effective as-of and retained untouched source fields.
    
    An undated TEMA holdings file may use the same official fund page's
    independently labelled holdings section; no date is inferred for other
    undated groups, and conflicting rows are left for the archive guard.
    """
    col='holding_asof' if kind=='holdings' else 'meta_asof'
    out=[]
    for _,rs in archive.grouped(data,kind).items():
        group=[dict(r) for r in rs]
        ticker=str(group[0].get('etf','')).upper()
        if any(archive.present(r.get('asof_adjustment')) for r in group):
            # Effective dates already assigned by this policy are idempotent.
            out.extend(group);continue
        datekeys={archive.datekey(r.get(col)) for r in group}
        hint=''
        if kind=='holdings' and ticker in TEMA and datekeys=={''} and tema_page_dates:
            hint=tema_page_dates.get(ticker,'')
        if hint:
            reported=hint
        elif len(datekeys)==1 and '' not in datekeys:
            reported=group[0].get(col)
        else:
            out.extend(group);continue
        times=[captured_at(r.get('fetched_at_taipei')) for r in group]
        if any(v is None for v in times):
            out.extend(group);continue
        # Use the source group's capture time, not the current workflow time.
        effective,reason=effective_date(reported,max(times),ticker,sessions)
        if not reason and hint and effective:
            reason='tema_official_holdings_date'
        elif reason and hint:
            reason='tema_official_holdings_date+'+reason
        if not effective or not reason:
            out.extend(group);continue
        iso=f'{effective[:4]}/{effective[4:6]}/{effective[6:]}'
        for row in group:
            row['source_'+col]=row.get(col,'')
            if hint:row['source_page_asof']=hint
            row['asof_adjustment']=reason
            row['asof_adjustment_capture']=row.get('fetched_at_taipei','')
            if allow_override:row['asof_user_override']='yes'
            row[col]=iso
            if kind=='leveraged':
                row['archive_original_snapshot_date']=row.get('snapshot_date','')
                row['snapshot_date']=effective
            out.append(row)
    return out
