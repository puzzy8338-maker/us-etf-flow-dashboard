"""Headless update; never label data with a future or unverified repair date."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse
import json
import collector as c
import archive
import date_policy
import ssga_xl
import tema_v2
import ishares_sector
import four_etfs
import vendor_backup

TZ = ZoneInfo('Asia/Taipei')
MARKET_TZ = ZoneInfo('America/New_York')


def market_today():
    return datetime.now(MARKET_TZ).strftime('%Y%m%d')


def checked_date(value, today):
    key = archive.datekey(value)
    if not key or key > today:
        raise ValueError(f'Invalid/future snapshot date: {value!r}; market today={today}')
    return key


def select_groups(df, kind, errors, today, target=None, quarantine=None, preserve_source_dates=False):
    """Reject future dates per ETF, and require exact dates when repairing."""
    col = 'holding_asof' if kind == 'holdings' else 'meta_asof'
    cols = ['issuer', 'etf'] if kind == 'leveraged' else ['etf']
    if df is None or df.empty or col not in df or 'etf' not in df:
        return c.pd.DataFrame()
    # Normalize only clear next-session/year anomalies before strict partitioning.
    raw_records=df.astype(object).where(df.notna(),'').to_dict('records')
    if not preserve_source_dates:
        df=c.pd.DataFrame(date_policy.adjusted_records(raw_records,kind))
    accepted = []
    group_cols = cols if 'issuer' in df else ['etf']
    for key, g in df.groupby(group_cols, sort=False, dropna=False):
        dates = {archive.datekey(v) for v in g[col]}
        if any(d > today for d in dates):
            errors.append(f'{kind} {key}: rejected future as-of dates {sorted(dates)}')
            if quarantine is not None:
                quarantine.extend(dict(r,archive_rejection_reason='future_date') for r in g.astype(object).where(g.notna(),'').to_dict('records'))
            continue
        if '' in dates or len(dates) != 1:
            errors.append(f'{kind} {key}: unverified as-of date(s) {sorted(dates)}; not archived under a trading date')
            if quarantine is not None:
                quarantine.extend(dict(r,archive_rejection_reason='unknown_or_conflicting_date') for r in g.astype(object).where(g.notna(),'').to_dict('records'))
            continue
        if target and dates != {target}:
            errors.append(f'{kind} {key}: wanted {target}, source as-of {sorted(dates)}; retained archive')
            continue
        if kind != 'holdings':
            metrics = [f for f in ('nav', 'aum_usd', 'shares_outstanding') if f in g]
            if not metrics or not any(archive.present(v) for f in metrics for v in g[f].dropna()):
                errors.append(f'{kind} {key}: no usable financial metrics; retained archive')
                if quarantine is not None:
                    quarantine.extend(dict(r,archive_rejection_reason='no_financial_metrics') for r in g.astype(object).where(g.notna(),'').to_dict('records'))
                continue
        accepted.append(g)
    return c.pd.concat(accepted, ignore_index=True) if accepted else df.iloc[:0].copy()


def write_partitioned(df, kind, output_dir):
    """Write whole, date-verified groups into their own trading-date files."""
    col = 'holding_asof' if kind == 'holdings' else 'meta_asof'
    if df is None or df.empty:
        return None
    records = []
    for date, frame in df.groupby(df[col].map(archive.datekey), sort=True):
        if not date:
            raise ValueError(f'Undated row passed date verification: {kind}')
        frame = frame.copy()
        if kind == 'leveraged':
            if 'snapshot_date' in frame:
                frame['archive_original_snapshot_date'] = frame['snapshot_date'].where(
                    frame['snapshot_date'].map(archive.datekey) != date, '')
            frame['snapshot_date'] = date
        fp = Path(output_dir) / archive.snapshot_filename(kind, date)
        frame.to_csv(fp, index=False, encoding='utf-8-sig')
        records.append({'date': date, 'rows': len(frame), 'etfs': int(frame['etf'].nunique()),
                        'dates': [date]})
    return {**records[-1], 'dates': [r['date'] for r in records], 'snapshots': records}


def recent_ishares_gaps(parts,tickers,today,errors):
    wanted=set(c.parse_ticker_list(tickers)) & set(ishares_sector.TICKERS)
    if not wanted:return
    now=datetime.now(TZ)
    recent=[d.strftime('%Y%m%d') for d in c.pd.date_range(
        c.pd.Timestamp(today)-c.pd.Timedelta(days=10),c.pd.Timestamp(today))
        if ishares_sector.verified_session(d.strftime('%Y%m%d'),now)][-3:]
    for kind in ('meta','holdings'):
        col='meta_asof' if kind=='meta' else 'holding_asof'
        known={t:set() for t in wanted}
        current={t:set() for t in wanted}
        for frame in parts[kind]:
            for t,g in frame.groupby('etf'):
                if t in current:
                    ds={archive.datekey(v) for v in g[col]}
                    current[t].update(ds-{''});known[t].update(ds-{''})
        for d in recent:
            file=archive.DATA/(archive.snapshot_filename(kind,d)+'.gz')
            if not file.exists():continue
            for _,g in archive.grouped(archive.rows(file),kind).items():
                t=g[0].get('etf')
                if t in known and {archive.datekey(r.get(col)) for r in g}=={d}:
                    if kind=='holdings' or all(archive.present(r.get('shares_outstanding')) for r in g):
                        known[t].add(d)
        for t in sorted(wanted):
            if not current[t]:continue
            newest=max(current[t])
            for d in recent:
                if d>=newest or d in known[t]:continue
                try:
                    fn=ishares_sector.fetch_meta if kind=='meta' else ishares_sector.fetch_holdings
                    df=fn(t,d,now=now)
                    accepted=select_groups(df,kind,errors,today,target=d,preserve_source_dates=True)
                    if not accepted.empty:parts[kind].append(accepted)
                except Exception as e:
                    errors.append(f'{t} {kind} recent gap {d}: {e}')


def recent_four_etf_gaps(parts,tickers,today,errors):
    """Repair only two recent missing dates supported by exact issuer history."""
    wanted=set(c.parse_ticker_list(tickers)) & four_etfs.TICKERS
    if not wanted:return
    now=datetime.now(TZ)
    recent=four_etfs.recent_sessions(now,3)
    for kind,supported in [('meta',{'GLD','XBI','PPA'}),('holdings',{'GLD','BOTZ'})]:
        col='holding_asof' if kind=='holdings' else 'meta_asof'
        current={t:set() for t in wanted & supported}
        if not current:continue
        for frame in parts[kind]:
            for t,g in frame.groupby('etf'):
                if t in current:current[t].update(archive.datekey(v) for v in g[col])
        for d in recent:
            path=archive.DATA/(archive.snapshot_filename(kind,d)+'.gz')
            known={r['etf'] for r in archive.rows(path) if archive.datekey(r.get(col))==d} if path.exists() else set()
            for t,dates in current.items():
                if not dates or d>=max(dates) or d in dates or t in known:continue
                try:
                    fn=four_etfs.fetch_holdings if kind=='holdings' else four_etfs.fetch_meta
                    df=fn(t,c.http_get,d,now)
                    accepted=select_groups(df,kind,errors,today,target=d,preserve_source_dates=True)
                    if not accepted.empty:parts[kind].append(accepted)
                except Exception as e:errors.append(f'{t} {kind} recent gap {d}: {e}')


def normal_snapshots(tickers, output_dir, today, target=None):
    """Keep independent dated holdings/meta; exact-date repairs never relabel."""
    parts = {'holdings': [], 'meta': []}
    quarantine = {'holdings': [], 'meta': []}
    errors = []
    for ticker in c.parse_ticker_list(tickers):
        raw={}
        holdings_fetch = ('holdings', lambda: c.fetch_etf_holdings(ticker, save_raw_dir=output_dir))
        if ticker in four_etfs.TICKERS:
            fetches = [('meta', lambda: four_etfs.fetch_meta(ticker,c.http_get,target)),
                       ('holdings', lambda: four_etfs.fetch_holdings(ticker,c.http_get,target))]
        elif ticker in ssga_xl.XL_TICKERS:
            # Official NAV history is authoritative, even when holdings lag.
            fetches = [('meta', lambda: ssga_xl.fetch_meta(
                ticker, c.http_get, c.fund_page_url(ticker), target=target)), holdings_fetch]
        elif ticker in ishares_sector.TICKERS:
            # Each issuer-reported date is independently verified. The dated
            # API can retrieve exact historical holdings (not today's proxy).
            fetches = [('meta', lambda: ishares_sector.fetch_meta(ticker,target)),
                       ('holdings', lambda: ishares_sector.fetch_holdings(ticker,target))]
        elif ticker in tema_v2.TICKERS:
            # The redesigned official Tema page links its full dated files.
            # Read the page once; metadata and holdings can succeed independently.
            try:
                page = tema_v2.load_page(ticker, c.http_get)
            except Exception as e:
                errors.append(f'{ticker} Tema official page: {e}')
                continue
            fetches = [('meta', lambda: tema_v2.parse_meta(page, ticker)),
                       ('holdings', lambda: tema_v2.fetch_holdings(page, ticker, c.http_get))]
        else:
            fetches = [holdings_fetch, ('meta', lambda: c.fetch_etf_meta(ticker))]
        for kind, fetch in fetches:
            try:
                df=fetch()
                if df is not None and not df.empty:raw[kind]=df
                else:errors.append(f'{ticker} {kind}: empty result')
            except Exception as e:
                errors.append(f'{ticker} {kind}: {e}')
        hints={}
        if ticker in date_policy.TEMA and 'meta' in raw and 'tema_holdings_page_asof' in raw['meta']:
            d=raw['meta']['tema_holdings_page_asof'].iloc[0]
            if archive.datekey(d):hints[ticker]=d
        for kind,df in raw.items():
            try:
                if ticker in ssga_xl.XL_TICKERS or ticker in ishares_sector.TICKERS or ticker in four_etfs.TICKERS:
                    # These official files state their own dates. Keep a dated
                    # workbook independent of the holdings release; do not
                    # shift a premature/malformed XL source to another session.
                    col = 'holding_asof' if kind == 'holdings' else 'meta_asof'
                    dates = {archive.datekey(v) for v in df[col]} if col in df else {''}
                    now = datetime.now(TZ)
                    if len(dates) != 1 or not all(ssga_xl.completed_session(d, now) for d in dates):
                        errors.append(f'{ticker} {kind}: unverified/uncompleted official date {sorted(dates)}; retained archive')
                        quarantine[kind].extend(dict(r, archive_rejection_reason='unverified_independent_source_date')
                                                for r in df.astype(object).where(df.notna(),'').to_dict('records'))
                        continue
                if kind=='holdings' and hints:
                    records=df.astype(object).where(df.notna(),'').to_dict('records')
                    df=c.pd.DataFrame(date_policy.adjusted_records(records,kind,hints))
                df=select_groups(df,kind,errors,today,target,quarantine[kind],
                                 preserve_source_dates=ticker in ssga_xl.XL_TICKERS or ticker in ishares_sector.TICKERS or ticker in four_etfs.TICKERS)
                if df.empty:continue
                parts[kind].append(df)
                if 'asof_adjustment' in df and df['asof_adjustment'].map(archive.present).any():
                    errors.append(f'{ticker} {kind}: effective as-of adjusted by prior-session policy; source date retained')
                if kind=='meta' and ticker in {'CIBR','HACK','BUG'}:
                    missing=[k for k in ('nav','aum_usd','shares_outstanding')
                             if k not in df or not df[k].map(archive.present).all()]
                    if missing:
                        note=str(df['note'].iloc[0]) if 'note' in df else ''
                        errors.append(f'{ticker} meta: missing {", ".join(missing)}; {note}')
            except Exception as e:
                errors.append(f'{ticker} {kind}: {e}')
    if not target:
        # If the provider jumps a session, fetch the exact missing recent day
        # after a later confirmed publication. Never infer an as-of date.
        recent_ishares_gaps(parts, tickers, today, errors)
        recent_four_etf_gaps(parts, tickers, today, errors)
    now=datetime.now(TZ)
    days=[target] if target else vendor_backup.session_dates(now,recent=5)
    if target and target<vendor_backup.START:days=[]
    backup=vendor_backup.repair(parts,c.parse_ticker_list(tickers),days,now)
    if backup['active']:
        errors.extend(backup['errors'])
        print('Licensed backup:',json.dumps(backup,ensure_ascii=False))
    result = {}
    for kind, frames in parts.items():
        if not frames:
            errors.append(f'{kind}: no usable requests, no file saved')
        else:
            df = c.pd.concat(frames, ignore_index=True)
            part = write_partitioned(df, kind, output_dir)
            if part:
                result[kind] = part
        if quarantine[kind]:
            archive.save_unverified_capture(kind,today,quarantine[kind])
    return result, errors


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--tickers', default=c.DEFAULT_ETF_TICKERS)
    p.add_argument('--snapshot-date', default='', help='Recollect only this verified as-of date (YYYYMMDD)')
    p.add_argument('--invalid-snapshot-date', default='', help='Explicit future archive date to recover and remove')
    p.add_argument('--request-file', help='JSON with snapshot_date and optional invalid_snapshot_date')
    a = p.parse_args()
    if a.request_file:
        request = json.loads(Path(a.request_file).read_text())
        if request.get('action') == 'prior_session_backfill':
            from backfill_session import backfill
            backfill(request)
            return
        if request.get('action') == 'normalize_archive':
            from normalize_archive import normalize
            normalize(request['recovery_commit'],request['recovery_date'])
            return
        a.snapshot_date = request['snapshot_date']
        a.invalid_snapshot_date = request.get('invalid_snapshot_date', '')
    started = datetime.now(TZ).isoformat(timespec='seconds')
    today = market_today()
    repair = checked_date(a.snapshot_date, today) if a.snapshot_date else None
    bad = archive.datekey(a.invalid_snapshot_date) if a.invalid_snapshot_date else None
    if a.invalid_snapshot_date and (not repair or not bad or bad <= today):
        p.error('invalid-snapshot-date requires a valid repair date and a strictly future archive date')
    with TemporaryDirectory() as tmp:
        info, errors = normal_snapshots(a.tickers, tmp, today, repair)
        existing_index = json.loads((archive.DATA / 'index.json').read_text()) if (archive.DATA / 'index.json').exists() else {'dates':[]}
        last_meta = next((d['date'] for d in existing_index['dates'] if d.get('meta') and d['date'] <= today),None)
        target = repair or info.get('meta', {}).get('date') or last_meta or info.get('holdings', {}).get('date')
        if target:
            parts = {}
            quarantine = []
            for name, fn in [
                ('tradr', c.fetch_tradr_snapshot), ('direxion', c.fetch_direxion_snapshot),
                ('roundhill', c.fetch_roundhill_leveraged_snapshot), ('rex', c.fetch_rex_leveraged_snapshot),
                ('granite', c.fetch_graniteshares_leveraged_snapshot),
            ]:
                try:
                    df, err = fn(target)
                    errors.extend(err)
                    parts[name + '_df'] = select_groups(df, 'leveraged', errors, today, repair, quarantine)
                except Exception as e:
                    errors.append(f'{name}: {e}')
            try:
                # The collector's combined file is intermediate only: do not
                # import it under the chosen request date. Partition by real as-of.
                with TemporaryDirectory() as intermediate:
                    combined, _ = c.save_combined_leveraged_snapshot(intermediate, target, **parts)
                info['leveraged'] = write_partitioned(combined,'leveraged',tmp)
            except Exception as e:
                errors.append(str(e))
            if quarantine:
                archive.save_unverified_capture('leveraged',today,quarantine)
        else:
            errors.append('No verified normal ETF date; leveraged target unknown. Archived data retained.')

        # Preserve independently verified rows from the mistaken archive as a
        # fallback only. Fresh official responses are imported afterwards.
        recovered = archive.recover_future_archive(bad, repair, today) if bad else []
        outcome = archive.import_dir(tmp, protect=True)
        if any(x['status']=='invalid' for x in outcome):
            raise RuntimeError(f'Date validation rejected an output, no commit: {outcome}')
        # Delete the explicitly named future archive only after recovery and
        # after attempting to fetch all official sources; git history retains it.
        removed = archive.remove_future_archive(bad, today) if bad else []
        archive.build_index()
        idx = json.loads((archive.DATA / 'index.json').read_text())
        actual = {}
        for kind in ('meta', 'holdings', 'leveraged'):
            date = repair or info.get(kind, {}).get('date')
            if date:
                actual[kind] = next((d.get(kind) for d in idx['dates'] if d['date'] == date), None)
        summary = {'started_at_taipei': started,
                   'completed_at_taipei': datetime.now(TZ).isoformat(timespec='seconds'),
                   'requested_snapshot_date': repair,
                   'status': 'partial' if errors or len(info) < 3 else 'fetched',
                   'fetched': info, 'archived': actual, 'archive_updates': outcome,
                   'archival_policy': 'verified_or_explicit_prior_session_effective_asof_per_etf',
                   'recovered_verified_rows': recovered, 'removed_invalid_files': removed,
                   'errors': errors}
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        (archive.DATA / 'last-run.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        if repair:
            (archive.DATA / f'repair-{repair}.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
